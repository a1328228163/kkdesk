part of 'remote_page.dart';

extension _KkRemoteControls on _RemotePageState {
  bool get _kkCanType =>
      gFFI.ffiModel.keyboard &&
      !gFFI.ffiModel.viewOnly &&
      inputModel.keyboardInputAllowed;

  Widget _kkSessionBody({required Widget body, required bool showRail}) {
    return Stack(
      fit: StackFit.expand,
      children: [
        body,
        if (showRail)
          Positioned.fill(
            child: SafeArea(
              child: Align(
                alignment: Alignment.centerRight,
                child: _kkToolbar(vertical: true),
              ),
            ),
          ),
      ],
    );
  }

  Widget _kkToolbar({required bool vertical}) {
    final windows = gFFI.ffiModel.isPeerWindows;
    final canType = gFFI.ffiModel.keyboard && !gFFI.ffiModel.viewOnly;
    final actions = [
      _kkTool(Icons.tune, '操作', _kkShowOperations),
      if (canType) _kkTool(Icons.keyboard, '键盘', _kkShowKeyboard),
      if (canType && windows) ...[
        _kkTool(Icons.desktop_windows, '桌面', () => _kkSendKey('d', {'Win'})),
        _kkTool(Icons.grid_view, '窗口', () => _kkSendKey('VK_TAB', {'Win'})),
      ],
      _kkTool(Icons.screen_rotation, '屏幕方向', _kkShowOrientation),
      _kkTool(
        vertical ? Icons.chevron_right : Icons.expand_more,
        '收起工具栏',
        () => setState(() => _showBar = false),
      ),
    ];
    return Material(
      color: const Color(0xf023252a),
      child: SafeArea(
        top: false,
        bottom: !vertical,
        child: SingleChildScrollView(
          scrollDirection: vertical ? Axis.vertical : Axis.horizontal,
          child: vertical
              ? Column(mainAxisSize: MainAxisSize.min, children: actions)
              : Row(mainAxisSize: MainAxisSize.min, children: actions),
        ),
      ),
    );
  }

  Widget _kkTool(IconData icon, String label, VoidCallback action) {
    return IconButton(
      constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
      tooltip: label,
      onPressed: action,
      icon: Icon(icon, color: Colors.white),
    );
  }

  Future<void> _kkShowOrientation() async {
    final mode = await showModalBottomSheet<String>(
      context: context,
      useSafeArea: true,
      builder: (sheetContext) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            for (final (value, label, icon) in [
              ('landscape', '横屏', Icons.stay_current_landscape),
              ('portrait', '竖屏', Icons.stay_current_portrait),
              ('auto', '跟随系统', Icons.screen_rotation),
            ])
              ListTile(
                leading: Icon(icon),
                title: Text(label),
                onTap: () => Navigator.pop(sheetContext, value),
              ),
          ],
        ),
      ),
    );
    if (!mounted || mode == null) return;
    await SystemChrome.setPreferredOrientations(switch (mode) {
      'landscape' => const [
        DeviceOrientation.landscapeLeft,
        DeviceOrientation.landscapeRight,
      ],
      'portrait' => const [DeviceOrientation.portraitUp],
      _ => const [],
    });
  }

  Future<void> _kkShowOperations() async {
    final model = gFFI.ffiModel;
    final result = await showModalBottomSheet<String>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (sheetContext) => SafeArea(
        child: FractionallySizedBox(
          heightFactor: 0.82,
          child: ListView(
            padding: const EdgeInsets.symmetric(vertical: 8),
            children: [
              if (model.keyboard && !model.viewOnly && !model.isPeerAndroid)
                AnimatedBuilder(
                  animation: Listenable.merge([model, model.virtualMouseMode]),
                  builder: (context, child) => Column(
                    children: [
                      SegmentedButton<bool>(
                        showSelectedIcon: false,
                        segments: const [
                          ButtonSegment(value: true, label: Text('屏幕触控')),
                          ButtonSegment(value: false, label: Text('鼠标指针')),
                        ],
                        selected: {model.touchMode},
                        onSelectionChanged: (selection) {
                          if (selection.single == model.touchMode) return;
                          model.toggleTouchMode();
                          if (model.touchMode) {
                            inputModel.setRelativeMouseMode(false);
                          }
                          unawaited(
                            bind.mainSetLocalOption(
                              key: kOptionTouchMode,
                              value: model.touchMode ? 'Y' : 'N',
                            ),
                          );
                        },
                      ),
                      SwitchListTile(
                        title: const Text('虚拟鼠标'),
                        value: model.virtualMouseMode.showVirtualMouse,
                        onChanged: (_) async {
                          await model.virtualMouseMode.toggleVirtualMouse();
                          if (!model.virtualMouseMode.showVirtualMouse) {
                            inputModel.setRelativeMouseMode(false);
                          }
                        },
                      ),
                    ],
                  ),
                ),
              if (bind.mainGetBuildinOption(
                    key: kOptionHideToolbarDisplaySettings,
                  ) !=
                  'Y')
                ListTile(
                  leading: const Icon(Icons.tv),
                  title: const Text('显示设置'),
                  onTap: () => Navigator.pop(sheetContext, 'display'),
                ),
              ListTile(
                leading: const Icon(Icons.more_horiz),
                title: const Text('更多操作'),
                onTap: () => Navigator.pop(sheetContext, 'more'),
              ),
              ListTile(
                leading: const Icon(Icons.message_outlined),
                title: const Text('聊天'),
                onTap: () => Navigator.pop(sheetContext, 'chat'),
              ),
              ListTile(
                leading: const Icon(Icons.close),
                title: const Text('断开连接'),
                onTap: () => Navigator.pop(sheetContext, 'close'),
              ),
            ],
          ),
        ),
      ),
    );
    if (!mounted) return;
    switch (result) {
      case 'display':
        showOptions(context, widget.id, gFFI.dialogManager);
      case 'more':
        showActions(widget.id);
      case 'chat':
        showChatOptions(widget.id);
      case 'close':
        clientClose(sessionId, gFFI);
    }
  }

  void _kkSendKey(String key, Set<String> modifiers) {
    if (!_kkCanType) return;
    bind.sessionInputKey(
      sessionId: sessionId,
      name: key,
      down: false,
      press: true,
      alt: modifiers.contains('Alt'),
      ctrl: modifiers.contains('Ctrl'),
      shift: modifiers.contains('Shift'),
      command: modifiers.contains('Win') || modifiers.contains('⌘'),
    );
  }

  Future<void> _kkShowKeyboard() async {
    if (!_kkCanType) {
      openKeyboard();
      return;
    }
    final useIme = await showModalBottomSheet<bool>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (_) => _KkKeyboardPanel(
        isMac: gFFI.ffiModel.pi.platform == kPeerPlatformMacOS,
        isWindows: gFFI.ffiModel.isPeerWindows,
        send: _kkSendKey,
      ),
    );
    if (mounted && useIme == true) openKeyboard();
  }
}

class _KkKeyboardPanel extends StatefulWidget {
  const _KkKeyboardPanel({
    required this.isMac,
    required this.isWindows,
    required this.send,
  });

  final bool isMac;
  final bool isWindows;
  final void Function(String, Set<String>) send;

  @override
  State<_KkKeyboardPanel> createState() => _KkKeyboardPanelState();
}

class _KkKeyboardPanelState extends State<_KkKeyboardPanel> {
  final _modifiers = <String>{};

  @override
  Widget build(BuildContext context) {
    final primary = widget.isMac ? '⌘' : 'Ctrl';
    return SafeArea(
      child: FractionallySizedBox(
        heightFactor: 0.76,
        child: DefaultTabController(
          length: 3,
          initialIndex: 1,
          child: Column(
            children: [
              Row(
                children: [
                  const Expanded(
                    child: TabBar(
                      tabs: [
                        Tab(text: '输入法'),
                        Tab(text: '快捷键'),
                        Tab(text: '电脑键盘'),
                      ],
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    tooltip: '关闭键盘',
                    onPressed: () => Navigator.pop(context),
                  ),
                ],
              ),
              Expanded(
                child: TabBarView(
                  children: [
                    Center(
                      child: FilledButton.icon(
                        icon: const Icon(Icons.keyboard),
                        label: const Text('打开手机输入法'),
                        onPressed: () => Navigator.pop(context, true),
                      ),
                    ),
                    _keyList([
                      for (final (letter, label) in [
                        ('c', '复制'),
                        ('v', '粘贴'),
                        ('x', '剪切'),
                        ('a', '全选'),
                        ('z', '撤销'),
                        ('s', '保存'),
                      ])
                        _key(
                          '$primary+${letter.toUpperCase()} $label',
                          () => widget.send(letter, {primary}),
                        ),
                      if (widget.isWindows) ...[
                        _key(
                          'Alt+Tab 切换应用',
                          () => widget.send('VK_TAB', {'Alt'}),
                        ),
                        _key('Win+D 显示桌面', () => widget.send('d', {'Win'})),
                        _key(
                          'Win+Tab 所有窗口',
                          () => widget.send('VK_TAB', {'Win'}),
                        ),
                      ],
                    ]),
                    _keyList([
                      for (final modifier in [
                        'Ctrl',
                        'Shift',
                        'Alt',
                        if (widget.isMac) '⌘',
                        if (widget.isWindows) 'Win',
                      ])
                        FilterChip(
                          label: Text(modifier),
                          selected: _modifiers.contains(modifier),
                          onSelected: (selected) => setState(() {
                            if (selected) {
                              _modifiers.add(modifier);
                            } else {
                              _modifiers.remove(modifier);
                            }
                          }),
                        ),
                      for (final key
                          in '1234567890qwertyuiopasdfghjklzxcvbnm'.split(''))
                        _key(key.toUpperCase(), () => _press(key)),
                      for (final (label, key) in [
                        ('Esc', 'VK_ESCAPE'),
                        ('Tab', 'VK_TAB'),
                        ('Space', 'VK_SPACE'),
                        ('Enter', 'VK_ENTER'),
                        ('退格', 'VK_BACK'),
                        ('←', 'VK_LEFT'),
                        ('↑', 'VK_UP'),
                        ('↓', 'VK_DOWN'),
                        ('→', 'VK_RIGHT'),
                      ])
                        _key(label, () => _press(key)),
                    ]),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _keyList(List<Widget> keys) => ListView(
    padding: const EdgeInsets.all(12),
    children: [Wrap(spacing: 8, runSpacing: 8, children: keys)],
  );

  Widget _key(String label, VoidCallback action) => OutlinedButton(
    style: OutlinedButton.styleFrom(
      minimumSize: const Size(48, 48),
      padding: const EdgeInsets.symmetric(horizontal: 12),
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(8)),
      ),
    ),
    onPressed: action,
    child: Text(label),
  );

  void _press(String key) {
    widget.send(key, _modifiers);
    if (_modifiers.isNotEmpty) setState(_modifiers.clear);
  }
}
