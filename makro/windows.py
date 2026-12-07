"""Warstwa Windows: wysyłanie wejścia (SendInput, wirtualny pad) i nasłuch
(globalne haki klawiatury/myszy, Raw Input dla ruchu myszy, XInput dla pada).

Wszystko przez ctypes – poza opcjonalnym modułem `vgamepad` (wirtualny pad Xbox)
nie trzeba nic doinstalowywać.
"""

from __future__ import annotations

import ctypes
import logging
import math
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes

from . import model

log = logging.getLogger("makro")

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
winmm = ctypes.WinDLL("winmm")

ULONG_PTR = ctypes.c_size_t
LRESULT = ctypes.c_ssize_t
_BITY = 8 * ctypes.sizeof(ctypes.c_void_p)


def _uchwyt(wartosc: int) -> ctypes.c_void_p:
    """Uchwyt z wartości ujemnej (np. HWND_MESSAGE = -3) w formie, którą przyjmie ctypes."""
    return ctypes.c_void_p(wartosc % (1 << _BITY))


# ------------------------------------------------------------------ stałe
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 0x0001, 0x0002, 0x0008
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP = 0x0020, 0x0040
MOUSEEVENTF_XDOWN, MOUSEEVENTF_XUP = 0x0080, 0x0100
MOUSEEVENTF_WHEEL, MOUSEEVENTF_HWHEEL = 0x0800, 0x1000
MOUSEEVENTF_VIRTUALDESK, MOUSEEVENTF_ABSOLUTE = 0x4000, 0x8000

WH_KEYBOARD_LL, WH_MOUSE_LL, HC_ACTION = 13, 14, 0
WM_QUIT = 0x0012
WM_TIMER = 0x0113
WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x0001, 0x0002, 0x0004, 0x4000
WM_INPUT = 0x00FF
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0100, 0x0101, 0x0104, 0x0105
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0201, 0x0202
WM_RBUTTONDOWN, WM_RBUTTONUP = 0x0204, 0x0205
WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0207, 0x0208
WM_MOUSEWHEEL = 0x020A
WM_XBUTTONDOWN, WM_XBUTTONUP = 0x020B, 0x020C
WM_MOUSEHWHEEL = 0x020E
LLKHF_EXTENDED, LLKHF_INJECTED = 0x01, 0x10
LLMHF_INJECTED = 0x01
PM_NOREMOVE = 0x0000
HWND_MESSAGE = -3
RIDEV_REMOVE, RIDEV_INPUTSINK = 0x00000001, 0x00000100
RID_INPUT = 0x10000003
RIM_TYPEMOUSE = 0
RI_MOUSE_WHEEL, RI_MOUSE_HWHEEL = 0x0400, 0x0800
MOUSE_MOVE_ABSOLUTE = 0x01
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
VK_PAUSE = 0x13
TOKEN_QUERY, TOKEN_ELEVATION = 0x0008, 20
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ERROR_ACCESS_DENIED = 5
ABOVE_NORMAL_PRIORITY_CLASS = 0x8000
THREAD_PRIORITY_HIGHEST = 2

# Znacznik w polu dwExtraInfo naszych symulowanych zdarzeń: odróżnia je od prawdziwych
# naciśnięć i od zdarzeń symulowanych przez inne programy (np. sterowniki klawiatur).
ZNACZNIK = 0x4D414B52   # "MAKR"
# Co ile ms zakładać haki od nowa. Windows po cichu zdejmuje hak, który choć raz odpowie
# za wolno (np. gdy gra mocno obciąża procesor) – bez tego skróty przestałyby działać.
ODNAWIANIE_HAKA_MS = 3000
# dopisywany przy ponownym uruchomieniu jako administrator (chroni przed pętlą uruchomień)
ARG_ADMIN = "--jako-administrator"

_PRZYCISKI_MSG = {
    WM_LBUTTONDOWN: ("lewy", True), WM_LBUTTONUP: ("lewy", False),
    WM_RBUTTONDOWN: ("prawy", True), WM_RBUTTONUP: ("prawy", False),
    WM_MBUTTONDOWN: ("srodkowy", True), WM_MBUTTONUP: ("srodkowy", False),
}
# Raw Input: bit w usButtonFlags -> (przycisk, wciśnięty)
_PRZYCISKI_RAW = [
    (0x0001, "lewy", True), (0x0002, "lewy", False),
    (0x0004, "prawy", True), (0x0008, "prawy", False),
    (0x0010, "srodkowy", True), (0x0020, "srodkowy", False),
    (0x0040, "x1", True), (0x0080, "x1", False),
    (0x0100, "x2", True), (0x0200, "x2", False),
]
_PRZYCISKI_SENDINPUT = {
    "lewy": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, 0),
    "prawy": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP, 0),
    "srodkowy": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP, 0),
    "x1": (MOUSEEVENTF_XDOWN, MOUSEEVENTF_XUP, 1),
    "x2": (MOUSEEVENTF_XDOWN, MOUSEEVENTF_XUP, 2),
}


# ------------------------------------------------------------------ struktury
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUT_U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_U)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [("usUsagePage", wintypes.USHORT), ("usUsage", wintypes.USHORT),
                ("dwFlags", wintypes.DWORD), ("hwndTarget", wintypes.HWND)]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [("dwType", wintypes.DWORD), ("dwSize", wintypes.DWORD),
                ("hDevice", wintypes.HANDLE), ("wParam", wintypes.WPARAM)]


class _RAWMOUSE_PRZYCISKI(ctypes.Structure):
    _fields_ = [("usButtonFlags", wintypes.USHORT), ("usButtonData", wintypes.USHORT)]


class _RAWMOUSE_U(ctypes.Union):
    _fields_ = [("ulButtons", wintypes.ULONG), ("przyciski", _RAWMOUSE_PRZYCISKI)]


class RAWMOUSE(ctypes.Structure):
    _fields_ = [("usFlags", wintypes.USHORT), ("u", _RAWMOUSE_U), ("ulRawButtons", wintypes.ULONG),
                ("lLastX", wintypes.LONG), ("lLastY", wintypes.LONG),
                ("ulExtraInformation", wintypes.ULONG)]


class RAWINPUT(ctypes.Structure):
    _fields_ = [("header", RAWINPUTHEADER), ("mouse", RAWMOUSE)]


class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [("wButtons", wintypes.WORD), ("bLeftTrigger", ctypes.c_ubyte),
                ("bRightTrigger", ctypes.c_ubyte), ("sThumbLX", ctypes.c_short),
                ("sThumbLY", ctypes.c_short), ("sThumbRX", ctypes.c_short),
                ("sThumbRY", ctypes.c_short)]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [("dwPacketNumber", wintypes.DWORD), ("Gamepad", XINPUT_GAMEPAD)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


# ------------------------------------------------------------------ funkcje WinAPI
def _f(funkcja, wynik, *argumenty):
    funkcja.restype = wynik
    funkcja.argtypes = argumenty
    return funkcja


P = ctypes.POINTER
SendInput = _f(user32.SendInput, wintypes.UINT, wintypes.UINT, P(INPUT), ctypes.c_int)
SetWindowsHookExW = _f(user32.SetWindowsHookExW, wintypes.HHOOK,
                       ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD)
CallNextHookEx = _f(user32.CallNextHookEx, LRESULT,
                    wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
UnhookWindowsHookEx = _f(user32.UnhookWindowsHookEx, wintypes.BOOL, wintypes.HHOOK)
GetMessageW = _f(user32.GetMessageW, wintypes.BOOL, P(wintypes.MSG), wintypes.HWND,
                 wintypes.UINT, wintypes.UINT)
PeekMessageW = _f(user32.PeekMessageW, wintypes.BOOL, P(wintypes.MSG), wintypes.HWND,
                  wintypes.UINT, wintypes.UINT, wintypes.UINT)
TranslateMessage = _f(user32.TranslateMessage, wintypes.BOOL, P(wintypes.MSG))
DispatchMessageW = _f(user32.DispatchMessageW, LRESULT, P(wintypes.MSG))
PostThreadMessageW = _f(user32.PostThreadMessageW, wintypes.BOOL, wintypes.DWORD, wintypes.UINT,
                        wintypes.WPARAM, wintypes.LPARAM)
GetCurrentThreadId = _f(kernel32.GetCurrentThreadId, wintypes.DWORD)
GetModuleHandleW = _f(kernel32.GetModuleHandleW, wintypes.HMODULE, wintypes.LPCWSTR)
GetForegroundWindow = _f(user32.GetForegroundWindow, wintypes.HWND)
GetWindowThreadProcessId = _f(user32.GetWindowThreadProcessId, wintypes.DWORD, wintypes.HWND,
                              P(wintypes.DWORD))
GetKeyNameTextW = _f(user32.GetKeyNameTextW, ctypes.c_int, wintypes.LONG, wintypes.LPWSTR,
                     ctypes.c_int)
GetSystemMetrics = _f(user32.GetSystemMetrics, ctypes.c_int, ctypes.c_int)
GetCursorPos = _f(user32.GetCursorPos, wintypes.BOOL, P(wintypes.POINT))
CreateWindowExW = _f(user32.CreateWindowExW, wintypes.HWND, wintypes.DWORD, wintypes.LPCWSTR,
                     wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                     ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE,
                     wintypes.LPVOID)
DestroyWindow = _f(user32.DestroyWindow, wintypes.BOOL, wintypes.HWND)
RegisterRawInputDevices = _f(user32.RegisterRawInputDevices, wintypes.BOOL, P(RAWINPUTDEVICE),
                             wintypes.UINT, wintypes.UINT)
GetRawInputData = _f(user32.GetRawInputData, wintypes.UINT, wintypes.HANDLE, wintypes.UINT,
                     wintypes.LPVOID, P(wintypes.UINT), wintypes.UINT)
RegisterHotKey = _f(user32.RegisterHotKey, wintypes.BOOL, wintypes.HWND, ctypes.c_int,
                    wintypes.UINT, wintypes.UINT)
UnregisterHotKey = _f(user32.UnregisterHotKey, wintypes.BOOL, wintypes.HWND, ctypes.c_int)
SetTimer = _f(user32.SetTimer, ULONG_PTR, wintypes.HWND, ULONG_PTR, wintypes.UINT, wintypes.LPVOID)
KillTimer = _f(user32.KillTimer, wintypes.BOOL, wintypes.HWND, ULONG_PTR)
GetWindowTextW = _f(user32.GetWindowTextW, ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
GetCurrentProcess = _f(kernel32.GetCurrentProcess, wintypes.HANDLE)
GetCurrentThread = _f(kernel32.GetCurrentThread, wintypes.HANDLE)
OpenProcess = _f(kernel32.OpenProcess, wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
CloseHandle = _f(kernel32.CloseHandle, wintypes.BOOL, wintypes.HANDLE)
SetPriorityClass = _f(kernel32.SetPriorityClass, wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD)
SetThreadPriority = _f(kernel32.SetThreadPriority, wintypes.BOOL, wintypes.HANDLE, ctypes.c_int)
OpenProcessToken = _f(advapi32.OpenProcessToken, wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD,
                      P(wintypes.HANDLE))
GetTokenInformation = _f(advapi32.GetTokenInformation, wintypes.BOOL, wintypes.HANDLE, ctypes.c_int,
                         wintypes.LPVOID, wintypes.DWORD, P(wintypes.DWORD))
ShellExecuteW = _f(shell32.ShellExecuteW, wintypes.HINSTANCE, wintypes.HWND, wintypes.LPCWSTR,
                   wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)


# ------------------------------------------------------------------ drobiazgi
def ustaw_dpi():
    """Współrzędne myszy w prawdziwych pikselach (ważne przy skalowaniu ekranu 125%, 150%...)."""
    try:
        f = user32.SetProcessDpiAwarenessContext
        f.restype, f.argtypes = wintypes.BOOL, [ctypes.c_void_p]
        if f(_uchwyt(-4)):   # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
            return
    except (AttributeError, OSError):
        pass
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
        return
    except (AttributeError, OSError):
        pass
    try:
        user32.SetProcessDPIAware()
    except (AttributeError, OSError):
        pass


def ustaw_id_aplikacji():
    """Własny identyfikator na pasku zadań: pokazuje ikonę Makro zamiast ikony Pythona."""
    try:
        f = ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID
        f.restype, f.argtypes = ctypes.c_long, [wintypes.LPCWSTR]
        f("Makro.NagrywanieMakr")
    except (AttributeError, OSError):
        pass


def podnies_priorytet():
    """Nieco wyższy priorytet: haki odpowiadają szybko, nawet gdy gra mocno obciąża procesor."""
    try:
        SetPriorityClass(GetCurrentProcess(), ABOVE_NORMAL_PRIORITY_CLASS)
    except (AttributeError, OSError):
        pass


def _podwyzszony(proces) -> bool | None:
    """Czy proces działa jako administrator (None = nie wiadomo)."""
    token = wintypes.HANDLE()
    if not OpenProcessToken(proces, TOKEN_QUERY, ctypes.byref(token)):
        # do procesu administratora zwykły program zwykle nie ma takiego dostępu
        return True if ctypes.get_last_error() == ERROR_ACCESS_DENIED else None
    try:
        wynik, n = wintypes.DWORD(), wintypes.DWORD()
        if GetTokenInformation(token, TOKEN_ELEVATION, ctypes.byref(wynik), ctypes.sizeof(wynik),
                               ctypes.byref(n)):
            return bool(wynik.value)
        return None
    finally:
        CloseHandle(token)


def jestem_administratorem() -> bool:
    return bool(_podwyzszony(GetCurrentProcess()))


def okno_administratora() -> str | None:
    """Tytuł okna na wierzchu, jeśli należy do innego programu działającego jako administrator.

    Windows nie pozwala zwykłemu programowi podsłuchiwać ani sterować takim oknem:
    nagrywanie go nie widzi, a symulowane naciśnięcia do niego nie docierają."""
    hwnd = GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value or pid.value == os.getpid():
        return None
    proces = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not proces:
        return None
    try:
        if not _podwyzszony(proces):
            return None
    finally:
        CloseHandle(proces)
    bufor = ctypes.create_unicode_buffer(256)
    GetWindowTextW(hwnd, bufor, 256)
    return bufor.value.strip() or "bez nazwy"


def uruchom_jako_administrator() -> bool:
    """Uruchamia program ponownie jako administrator (Windows zapyta o zgodę).

    Zwraca True, jeśli nowa kopia wystartowała – wtedy bieżąca powinna się zamknąć."""
    if getattr(sys, "frozen", False):   # plik .exe z PyInstallera
        program, parametry, katalog = sys.executable, ARG_ADMIN, os.path.dirname(sys.executable)
    else:
        program = sys.executable
        okienkowy = os.path.join(os.path.dirname(program), "pythonw.exe")
        if os.path.basename(program).lower() == "python.exe" and os.path.isfile(okienkowy):
            program = okienkowy   # bez czarnego okna konsoli
        skrypt = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
        if os.path.basename(skrypt) == "__main__.py":   # uruchomione jako: python -m makro
            parametry, katalog = f"-m makro {ARG_ADMIN}", os.path.dirname(os.path.dirname(skrypt))
        else:
            parametry, katalog = subprocess.list2cmdline([skrypt, ARG_ADMIN]), os.path.dirname(skrypt)
    wynik = ShellExecuteW(None, "runas", program, parametry, katalog, 1)
    return (wynik or 0) > 32


def nazwa_klawisza_systemowa(scan: int, ext: bool) -> str | None:
    bufor = ctypes.create_unicode_buffer(64)
    n = GetKeyNameTextW((scan << 16) | (int(bool(ext)) << 24), bufor, 64)
    return bufor.value.capitalize() if n > 0 else None


def wlasne_okno_aktywne() -> bool:
    """Czy na wierzchu jest okno tego programu (wtedy nie nagrywamy kliknięć w nim)."""
    hwnd = GetForegroundWindow()
    if not hwnd:
        return False
    pid = wintypes.DWORD()
    GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value == os.getpid()


def ciemny_pasek_tytulu(okno, ciemny: bool):
    """Ciemny pasek tytułu okna (Windows 10 20H1+ i Windows 11). Na starszych nic nie robi."""
    try:
        okno.update_idletasks()
        GetParent = _f(user32.GetParent, wintypes.HWND, wintypes.HWND)
        hwnd = GetParent(okno.winfo_id()) or okno.winfo_id()
        dwm = ctypes.WinDLL("dwmapi")
        dwm.DwmSetWindowAttribute.restype = ctypes.c_long
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, wintypes.LPVOID,
                                              wintypes.DWORD]
        wartosc = ctypes.c_int(1 if ciemny else 0)
        for atrybut in (20, 19):   # DWMWA_USE_IMMERSIVE_DARK_MODE (19 w starszych Windows 10)
            if dwm.DwmSetWindowAttribute(hwnd, atrybut, ctypes.byref(wartosc), ctypes.sizeof(wartosc)) == 0:
                break
    except Exception:
        pass


def _zaladuj_xinput():
    for nazwa in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
        try:
            dll = ctypes.WinDLL(nazwa)
        except OSError:
            continue
        f = dll.XInputGetState
        f.restype, f.argtypes = wintypes.DWORD, [wintypes.DWORD, P(XINPUT_STATE)]
        return f
    return None


# ------------------------------------------------------------------ wyjście
class WyjscieWindows:
    """Symuluje klawiaturę i mysz (SendInput z kodami skanowania – działa w grach)
    oraz wirtualny pad Xbox 360 (moduł vgamepad + sterownik ViGEmBus)."""

    def __init__(self):
        self.zablokowane = False   # True, gdy Windows odrzucił symulowane wejście
        self._pad = None

    def _wyslij(self, *wejscia):
        n = len(wejscia)
        tablica = (INPUT * n)(*wejscia)
        if SendInput(n, tablica, ctypes.sizeof(INPUT)) != n:
            self.zablokowane = True

    def klawisz(self, scan, ext, vk, wcisniety):
        we = INPUT()
        we.type = INPUT_KEYBOARD
        flagi = KEYEVENTF_EXTENDEDKEY if ext else 0
        if scan and vk != VK_PAUSE:
            we.ki.wScan = scan
            flagi |= KEYEVENTF_SCANCODE
        else:
            we.ki.wVk = vk
        if not wcisniety:
            flagi |= KEYEVENTF_KEYUP
        we.ki.dwFlags = flagi
        we.ki.dwExtraInfo = ZNACZNIK
        self._wyslij(we)

    def _mysz(self, flagi, dane=0, dx=0, dy=0):
        we = INPUT()
        we.type = INPUT_MOUSE
        we.mi.dx, we.mi.dy = dx, dy
        we.mi.mouseData = dane & 0xFFFFFFFF
        we.mi.dwFlags = flagi
        we.mi.dwExtraInfo = ZNACZNIK
        self._wyslij(we)

    def mysz_przycisk(self, przycisk, wcisniety):
        dol, gora, dane = _PRZYCISKI_SENDINPUT[przycisk]
        self._mysz(dol if wcisniety else gora, dane)

    def mysz_kolko(self, delta, poziome=False):
        self._mysz(MOUSEEVENTF_HWHEEL if poziome else MOUSEEVENTF_WHEEL, int(delta))

    def mysz_ruch(self, dx, dy):
        self._mysz(MOUSEEVENTF_MOVE, 0, int(dx), int(dy))

    def mysz_pozycja(self, x, y):
        vx, vy = GetSystemMetrics(SM_XVIRTUALSCREEN), GetSystemMetrics(SM_YVIRTUALSCREEN)
        vw, vh = GetSystemMetrics(SM_CXVIRTUALSCREEN), GetSystemMetrics(SM_CYVIRTUALSCREEN)
        nx = round((x - vx) * 65535 / max(1, vw - 1))
        ny = round((y - vy) * 65535 / max(1, vh - 1))
        self._mysz(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, 0, nx, ny)

    # ---- wirtualny pad
    def pad_przygotuj(self):
        """Tworzy wirtualny pad. Zwraca (ok, komunikat_bledu, czy_nowy)."""
        if self._pad is not None:
            return True, "", False
        try:
            import vgamepad
        except ImportError:
            return False, ("Brak modułu vgamepad – potrzebny do odtwarzania kontrolera.\n"
                           "Zainstaluj Makro instalatorem (Makro_instalator.exe) albo uruchom "
                           "instaluj.bat z wersji ZIP."), False
        except Exception as e:
            return False, f"Nie udało się wczytać modułu vgamepad:\n{e}", False
        try:
            self._pad = vgamepad.VX360Gamepad()
        except Exception as e:   # najczęściej: brak sterownika ViGEmBus
            return False, ("Nie udało się utworzyć wirtualnego pada – prawdopodobnie brakuje "
                           "sterownika ViGEmBus.\n"
                           "Uruchom ponownie Makro_instalator.exe i zaznacz „Sterownik wirtualnego "
                           "pada” (w wersji ZIP: instaluj.bat), potem uruchom ponownie komputer."
                           f"\n\n{e}"), False
        return True, "", True

    def pad(self, stan):
        if self._pad is None:
            return
        b, lt, rt, lx, ly, px, py = (int(v) for v in stan)
        r = self._pad.report
        r.wButtons = b & 0xFFFF
        r.bLeftTrigger = min(255, max(0, lt))
        r.bRightTrigger = min(255, max(0, rt))
        r.sThumbLX, r.sThumbLY = (min(32767, max(-32768, v)) for v in (lx, ly))
        r.sThumbRX, r.sThumbRY = (min(32767, max(-32768, v)) for v in (px, py))
        self._pad.update()


# ------------------------------------------------------------------ nasłuch
class _WatekKomunikatow(threading.Thread):
    """Wątek z pętlą komunikatów Windows – wymagany przez haki, skróty i Raw Input.

    Gdy `typ_haka` jest ustawiony, wątek zakłada globalny hak i co kilka sekund zakłada go od
    nowa: Windows po cichu zdejmuje hak, który choć raz odpowie za wolno."""

    typ_haka = None

    def __init__(self, nazwa):
        super().__init__(name=nazwa, daemon=True)
        self.tid = None
        self.gotowy = threading.Event()
        self.blad = None
        self._proc = HOOKPROC(self._obsluga)   # referencja musi żyć tak długo jak hak
        self._hak = None
        self._zegar = None
        self.odnowienia = 0

    def ustaw(self):
        pass

    def sprzataj(self):
        pass

    def komunikat(self, msg):
        pass

    def _obsluga(self, n_code, w_param, l_param):
        return CallNextHookEx(None, n_code, w_param, l_param)

    def _zaloz_hak(self):
        """Zakłada nowy hak, a dopiero potem zdejmuje stary – bez przerwy w nasłuchu."""
        nowy = SetWindowsHookExW(self.typ_haka, self._proc, GetModuleHandleW(None), 0)
        if not nowy:
            if self._hak:
                return   # zostaje dotychczasowy
            raise ctypes.WinError(ctypes.get_last_error())
        stary, self._hak = self._hak, nowy
        if stary:
            UnhookWindowsHookEx(stary)
            self.odnowienia += 1

    def _zdejmij_hak(self):
        if self._zegar:
            KillTimer(None, self._zegar)
            self._zegar = None
        if self._hak:
            UnhookWindowsHookEx(self._hak)
            self._hak = None

    def _sprzataj_wszystko(self):
        try:
            self.sprzataj()
        finally:
            self._zdejmij_hak()

    def run(self):
        self.tid = GetCurrentThreadId()
        SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_HIGHEST)
        msg = wintypes.MSG()
        PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_NOREMOVE)   # tworzy kolejkę komunikatów
        try:
            if self.typ_haka is not None:
                self._zaloz_hak()
            self.ustaw()
            if self._hak:
                self._zegar = SetTimer(None, 0, ODNAWIANIE_HAKA_MS, None)
        except Exception as e:
            self.blad = e
            self.gotowy.set()
            self._sprzataj_wszystko()
            return
        self.gotowy.set()
        try:
            while True:
                r = GetMessageW(ctypes.byref(msg), None, 0, 0)
                if r == 0 or r == -1:
                    break
                if msg.message == WM_TIMER and not msg.hWnd and self._zegar and msg.wParam == self._zegar:
                    self._zaloz_hak()
                    continue
                self.komunikat(msg)
                TranslateMessage(ctypes.byref(msg))
                DispatchMessageW(ctypes.byref(msg))
        finally:
            self._sprzataj_wszystko()

    def uruchom(self):
        self.start()
        self.gotowy.wait(5)
        if self.blad:
            raise self.blad

    def zakoncz(self):
        if self.tid and self.is_alive():
            PostThreadMessageW(self.tid, WM_QUIT, 0, 0)
            self.join(2)


class _HakKlawiatury(_WatekKomunikatow):
    """Globalny nasłuch klawiatury i skróty programu (F8/F9/F10).

    Skróty obsługuje przede wszystkim hak: „zjada” naciśnięcie, więc nie trafia ono do gry.
    Te same klawisze są też zarejestrowane w Windows (RegisterHotKey) jako zapas – działają,
    gdy hak naciśnięcia nie zobaczy (gra uruchomiona jako administrator, hak zdjęty przez
    Windows). Naciśnięcie zjedzone przez hak nie jest już zgłaszane przez Windows, więc
    skrót nie zadziała dwa razy."""

    typ_haka = WH_KEYBOARD_LL

    def __init__(self, na_zdarzenie, skroty=()):
        super().__init__("hak-klawiatury")
        self.na_zdarzenie = na_zdarzenie
        self.skroty = tuple(skroty)
        self.zarejestrowane = []   # identyfikatory skrótów przyjętych przez Windows

    def ustaw(self):
        for vk in self.skroty:
            for mod in range(8):   # także z wciśniętym Altem/Ctrl/Shiftem (np. bieg w grze)
                ident = vk * 8 + mod
                if RegisterHotKey(None, ident, mod | MOD_NOREPEAT, vk):
                    self.zarejestrowane.append(ident)

    def sprzataj(self):
        for ident in self.zarejestrowane:
            UnregisterHotKey(None, ident)
        self.zarejestrowane = []

    def komunikat(self, msg):
        if msg.message == WM_HOTKEY:
            try:
                self.na_zdarzenie(("s", (msg.lParam >> 16) & 0xFFFF))
            except Exception:
                log.exception("Błąd obsługi skrótu")

    def _obsluga(self, n_code, w_param, l_param):
        if n_code == HC_ACTION:
            try:
                kb = KBDLLHOOKSTRUCT.from_address(l_param)
                z = ("k", kb.scanCode & 0xFF, bool(kb.flags & LLKHF_EXTENDED), kb.vkCode,
                     w_param in (WM_KEYDOWN, WM_SYSKEYDOWN), kb.dwExtraInfo == ZNACZNIK)
                if self.na_zdarzenie(z):
                    return 1   # zdarzenie "zjedzone" – np. skrót F8/F9 nie trafi do gry
            except Exception:
                log.exception("Błąd w haku klawiatury")
        return CallNextHookEx(None, n_code, w_param, l_param)


class _HakMyszy(_WatekKomunikatow):
    """Nasłuch myszy przez Raw Input: przyciski, kółko, ruch względny (kamera w grach)
    albo pozycja kursora.

    Raw Input nie wstrzymuje myszy w całym systemie. Globalny hak myszy (WH_MOUSE_LL)
    tak robi: Windows czeka na jego odpowiedź przy każdym ruchu i kliknięciu, a powolny
    hak (np. przy obciążonym procesorze) potrafi przyblokować kursor i kliknięcia –
    także w oknie samego Makro."""

    def __init__(self, na_zdarzenie, przyciski: bool, ruch: str | None):
        super().__init__("nasluch-myszy")
        self.na_zdarzenie = na_zdarzenie
        self.przyciski = przyciski
        self.ruch = ruch
        self._okno = None
        self._bufor = ctypes.create_string_buffer(256)
        self._kursor = wintypes.POINT()

    def ustaw(self):
        self._okno = CreateWindowExW(0, "STATIC", "MakroRawInput", 0, 0, 0, 0, 0,
                                     _uchwyt(HWND_MESSAGE), None, GetModuleHandleW(None), None)
        if not self._okno:
            raise ctypes.WinError(ctypes.get_last_error())
        rid = RAWINPUTDEVICE(0x01, 0x02, RIDEV_INPUTSINK, self._okno)   # 0x01/0x02 = mysz
        if not RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(rid)):
            raise ctypes.WinError(ctypes.get_last_error())

    def sprzataj(self):
        if self._okno:
            rid = RAWINPUTDEVICE(0x01, 0x02, RIDEV_REMOVE, None)
            RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(rid))
            DestroyWindow(self._okno)
            self._okno = None

    def komunikat(self, msg):
        if msg.message != WM_INPUT:
            return
        try:
            self._raw_input(msg.lParam)
        except Exception:
            log.exception("Błąd w nasłuchu myszy")

    def _raw_input(self, uchwyt):
        rozmiar = wintypes.UINT(ctypes.sizeof(self._bufor))
        n = GetRawInputData(uchwyt, RID_INPUT, self._bufor, ctypes.byref(rozmiar),
                            ctypes.sizeof(RAWINPUTHEADER))
        if n == 0 or n == 0xFFFFFFFF or n < ctypes.sizeof(RAWINPUTHEADER):
            return
        ri = RAWINPUT.from_buffer(self._bufor)
        # hDevice == 0 oznacza wejście symulowane programowo – pomijamy.
        if ri.header.dwType != RIM_TYPEMOUSE or not ri.header.hDevice:
            return
        m = ri.mouse
        if self.przyciski:
            flagi = m.u.przyciski.usButtonFlags
            if flagi:
                for bit, przycisk, wcisniety in _PRZYCISKI_RAW:
                    if flagi & bit:
                        self.na_zdarzenie(("m", przycisk, wcisniety, False))
                delta = ctypes.c_short(m.u.przyciski.usButtonData).value
                if flagi & RI_MOUSE_WHEEL:
                    self.na_zdarzenie(("w", delta, False, False))
                if flagi & RI_MOUSE_HWHEEL:
                    self.na_zdarzenie(("w", delta, True, False))
        dx, dy = m.lLastX, m.lLastY
        bezwzgledny = bool(m.usFlags & MOUSE_MOVE_ABSOLUTE)
        if self.ruch == "wzgledny":
            if not bezwzgledny and (dx or dy):
                self.na_zdarzenie(("r", dx, dy))
        elif self.ruch == "pozycja":
            if bezwzgledny or dx or dy:
                if GetCursorPos(ctypes.byref(self._kursor)):
                    self.na_zdarzenie(("a", self._kursor.x, self._kursor.y, False))


class _CzytnikPada(threading.Thread):
    """Odczytuje stan pada (XInput) ~250 razy na sekundę i zgłasza istotne zmiany."""

    MARTWA_STREFA = 3000   # drgania gałki przy środku traktujemy jak środek

    def __init__(self, xinput, na_zdarzenie):
        super().__init__(name="czytnik-pada", daemon=True)
        self.xinput = xinput
        self.na_zdarzenie = na_zdarzenie
        self._stop = threading.Event()

    def zakoncz(self):
        self._stop.set()
        self.join(1)

    @classmethod
    def _oczysc(cls, g):
        lx, ly, px, py = g.sThumbLX, g.sThumbLY, g.sThumbRX, g.sThumbRY
        if math.hypot(lx, ly) < cls.MARTWA_STREFA:
            lx = ly = 0
        if math.hypot(px, py) < cls.MARTWA_STREFA:
            px = py = 0
        lt = g.bLeftTrigger if g.bLeftTrigger >= 10 else 0
        rt = g.bRightTrigger if g.bRightTrigger >= 10 else 0
        return (g.wButtons, lt, rt, lx, ly, px, py)

    @staticmethod
    def _istotna(a, b):
        if a[0] != b[0]:
            return True
        for i in (1, 2):
            if a[i] != b[i] and (abs(a[i] - b[i]) > 8 or b[i] in (0, 255)):
                return True
        for i in (3, 5):
            if a[i:i + 2] != b[i:i + 2] and (b[i:i + 2] == (0, 0) or abs(a[i] - b[i]) > 600
                                              or abs(a[i + 1] - b[i + 1]) > 600):
                return True
        return False

    def run(self):
        s = XINPUT_STATE()
        polaczone, baza = [], {}
        nastepne_szukanie = 0.0
        aktywny, ostatni = None, None
        while not self._stop.is_set():
            teraz = time.perf_counter()
            if aktywny is None and teraz >= nastepne_szukanie:
                # Szukanie odłączonych padów jest wolne, więc robimy to raz na sekundę.
                polaczone = []
                for i in range(4):
                    if self.xinput(i, ctypes.byref(s)) == 0:
                        polaczone.append(i)
                        baza.setdefault(i, s.dwPacketNumber)
                nastepne_szukanie = teraz + 1.0
            for i in ([aktywny] if aktywny is not None else polaczone):
                if self.xinput(i, ctypes.byref(s)) != 0:
                    continue
                if aktywny is None:
                    if s.dwPacketNumber == baza[i]:
                        continue
                    aktywny = i   # nagrywamy pad, którego użyto jako pierwszego
                stan = self._oczysc(s.Gamepad)
                if ostatni is None or self._istotna(ostatni, stan):
                    ostatni = stan
                    try:
                        self.na_zdarzenie(("p",) + stan)
                    except Exception:
                        log.exception("Błąd w odczycie pada")
            time.sleep(0.004)


# ------------------------------------------------------------------ całość
class SystemWindows:
    nazwa = "Windows"
    dziala = True

    def __init__(self):
        ustaw_dpi()
        ustaw_id_aplikacji()
        podnies_priorytet()
        winmm.timeBeginPeriod(1)   # dokładniejsze odmierzanie czasu (1 ms zamiast ~16 ms)
        self.wyjscie = WyjscieWindows()
        self.xinput = _zaladuj_xinput()
        self._hak_klawiatury = None
        self._hak_myszy = None
        self._czytnik_pada = None
        self._zamkniety = False
        model.nazwa_systemowa = nazwa_klawisza_systemowa

    def start(self, na_zdarzenie, skroty=()):
        """Globalny nasłuch klawiatury (skróty F8/F9/F10 i nagrywanie)."""
        self._hak_klawiatury = _HakKlawiatury(na_zdarzenie, skroty)
        self._hak_klawiatury.uruchom()

    def nagrywanie_start(self, na_zdarzenie, przyciski_myszy: bool, ruch: str | None, pad: bool):
        log.info("Nagrywanie: mysz=%s, ruch=%s, pad=%s", przyciski_myszy, ruch, pad)
        if przyciski_myszy or ruch:
            self._hak_myszy = _HakMyszy(na_zdarzenie, przyciski_myszy, ruch)
            try:
                self._hak_myszy.uruchom()
            except Exception:
                self._hak_myszy = None
                raise
        if pad and self.xinput:
            self._czytnik_pada = _CzytnikPada(self.xinput, na_zdarzenie)
            self._czytnik_pada.start()

    def nagrywanie_stop(self):
        if self._hak_myszy:
            self._hak_myszy.zakoncz()
            self._hak_myszy = None
        if self._czytnik_pada:
            self._czytnik_pada.zakoncz()
            self._czytnik_pada = None
        hk = self._hak_klawiatury
        if hk:
            log.info("Hak klawiatury: odnowiony %d razy, skróty w Windows: %d",
                     hk.odnowienia, len(hk.zarejestrowane))

    def zamknij(self):
        self.nagrywanie_stop()
        if self._hak_klawiatury:
            self._hak_klawiatury.zakoncz()
            self._hak_klawiatury = None
        if not self._zamkniety:
            self._zamkniety = True
            winmm.timeEndPeriod(1)

    def wlasne_okno_aktywne(self) -> bool:
        return wlasne_okno_aktywne()

    def jestem_administratorem(self) -> bool:
        return jestem_administratorem()

    def okno_administratora(self) -> str | None:
        return okno_administratora()

    def uruchom_jako_administrator(self) -> bool:
        return uruchom_jako_administrator()

    def ciemny_pasek(self, okno, ciemny: bool):
        ciemny_pasek_tytulu(okno, ciemny)

    def pady(self) -> list[int]:
        if not self.xinput:
            return []
        s = XINPUT_STATE()
        return [i for i in range(4) if self.xinput(i, ctypes.byref(s)) == 0]

    def dzwiek(self, rodzaj: str):
        tony = {"start": [(880, 90)], "stop": [(440, 120)], "nagrywanie": [(660, 80), (990, 80)],
                "pauza": [(550, 70)], "blad": [(300, 250)]}.get(rodzaj, [])

        def graj():
            import winsound
            for f, ms in tony:
                try:
                    winsound.Beep(f, ms)
                except RuntimeError:
                    pass

        threading.Thread(target=graj, daemon=True).start()
