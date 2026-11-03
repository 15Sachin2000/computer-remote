"""Foreground-player shortcuts. Never promises exact seeking for unknown players."""
def foreground(system):
    try:
        if system == 'Darwin':
            from AppKit import NSWorkspace
            import HIServices as AX
            application = NSWorkspace.sharedWorkspace().frontmostApplication()
            element = AX.AXUIElementCreateApplication(application.processIdentifier())
            AX.AXUIElementSetMessagingTimeout(element, .15)
            def attr(item, name):
                error, value = AX.AXUIElementCopyAttributeValue(item, name, None)
                return None if error else value
            window = attr(element, 'AXFocusedWindow')
            focused = attr(element, 'AXFocusedUIElement')
            role = str(attr(focused, 'AXRole') or '') if focused else ''
            title = str(attr(window, 'AXTitle') or '') if window else ''
            return {'app': str(application.localizedName()), 'title': title,
                    'editable': role in {'AXTextField', 'AXTextArea', 'AXComboBox', 'AXSearchField'}}
        import ctypes
        from ctypes import wintypes
        user = ctypes.windll.user32
        user.GetForegroundWindow.restype = wintypes.HWND
        handle = user.GetForegroundWindow()
        text = ctypes.create_unicode_buffer(2048)
        user.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        user.GetWindowTextW(handle, text, len(text))
        class GUIINFO(ctypes.Structure):
            _fields_ = [('cbSize', wintypes.DWORD), ('flags', wintypes.DWORD),
                        ('hwndActive', wintypes.HWND), ('hwndFocus', wintypes.HWND),
                        ('hwndCapture', wintypes.HWND), ('hwndMenuOwner', wintypes.HWND),
                        ('hwndMoveSize', wintypes.HWND), ('hwndCaret', wintypes.HWND), ('rcCaret', wintypes.RECT)]
        info = GUIINFO();info.cbSize=ctypes.sizeof(info)
        user.GetGUIThreadInfo(0, ctypes.byref(info))
        class_name = ctypes.create_unicode_buffer(256)
        user.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        user.GetClassNameW(info.hwndFocus, class_name, 256)
        return {'app': 'Active Windows player', 'title': text.value,
                'editable': 'edit' in class_name.value.lower()}
    except Exception:
        return {'app': 'Unknown player', 'title': '', 'editable': False}


def resolve_profile(state):
    value = (state.get('app', '') + ' ' + state.get('title', '')).lower()
    for profile in ('youtube', 'netflix', 'vlc'):
        if profile in value:
            return profile
    return 'generic'


def media_shortcut(system, action, profile, state):
    automatic = profile == 'auto'
    profile = resolve_profile(state) if automatic else profile
    if automatic and profile == 'generic' and action in {'seek_forward', 'seek_backward', 'fullscreen'}:
        raise RuntimeError('Player not recognized. Focus the video or choose a player profile; Generic seek is player-dependent.')
    if state.get('editable'):
        raise RuntimeError('A text field is focused. Click the video/player first, then try again.')
    if action in {'seek_forward', 'seek_backward'}:
        forward = action == 'seek_forward'
        if profile == 'youtube':
            return (('l' if forward else 'j',), '10-second seek shortcut sent')
        if profile == 'netflix':
            return (('right' if forward else 'left',), '10-second seek shortcut sent')
        if profile == 'vlc':
            return ((('cmd', 'alt') if system == 'Darwin' else ('alt',)) + ('right' if forward else 'left',), '10-second VLC shortcut sent; custom hotkeys may differ')
        # The caller only permits this for an explicitly chosen Generic profile.
        return (('right' if forward else 'left',), 'Generic seek sent; jump duration depends on the player')
    if action == 'fullscreen':
        return (('cmd', 'f') if profile == 'vlc' and system == 'Darwin' else ('f',), 'Fullscreen shortcut sent')
    if action == 'play_pause':
        return (('k',) if profile == 'youtube' else ('cmd', 'p') if profile == 'vlc' and system == 'Darwin' else ('space',), 'Play/pause shortcut sent')
    raise ValueError('Unsupported player shortcut')
