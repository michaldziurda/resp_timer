from datetime import datetime

from nicegui import ui

from data_store import DataStore, format_seconds, parse_time_input

BTN_CLASSES = 'flex-1 text-xs justify-center no-wrap q-px-xs'

CARD_COLORS = [
    ('#27272a', 'Default'),
    ('#7f1d1d', 'Red'),
    ('#1e3a5f', 'Blue'),
    ('#14532d', 'Green'),
    ('#581c87', 'Purple'),
    ('#78350f', 'Amber'),
    ('#164e63', 'Cyan'),
    ('#831843', 'Pink'),
]


class SpawnCard:
    def __init__(self, store: DataStore, location: str, on_remove, on_record):
        self.store = store
        self.location = location
        self.selected_spawn: str | None = None
        self.is_running = False
        self.confirming_stop = False
        self.start_time: datetime | None = None
        self.color: str = CARD_COLORS[0][0]
        self.channel: str | None = None
        self.expected_override: float | None = None
        self.use_predefined: bool = False
        self.db_id: int | None = None
        self._on_remove = on_remove
        self._on_record = on_record
        self._elapsed_label = None
        self._expected_input = None
        self._resp_time_label = None
        self._card_el = None
        self._is_blinking = False

    def _get_expected_time(self) -> float | None:
        if self.expected_override is not None:
            return self.expected_override
        if self.use_predefined and self.selected_spawn:
            t = self.store.get_spawn_time(self.selected_spawn)
            if t is not None:
                return t
        if self.selected_spawn and self._server:
            return self.store.get_average(self.selected_spawn, self._server, self.location)
        return None

    def _expected_display_value(self) -> str:
        t = self._get_expected_time()
        return format_seconds(t) if t is not None else ''

    def _expected_source_hint(self) -> str:
        if self.expected_override is not None:
            return 'custom'
        if self.use_predefined and self.selected_spawn:
            t = self.store.get_spawn_time(self.selected_spawn)
            if t is not None:
                return 'predefined'
        if self.selected_spawn and self._server:
            avg = self.store.get_average(self.selected_spawn, self._server, self.location)
            if avg is not None:
                return 'avg'
        return ''

    def render(self, server: str, channels: list[str] | None = None):
        self._server = server
        self._is_blinking = False

        self._card_el = ui.card().classes('w-[15rem] text-white') \
            .style(f'background-color: {self.color}') \
            .props('class="q-pa-sm"')

        with self._card_el:
            with ui.menu().props('context-menu'):
                ui.label('Color').classes('text-xs text-zinc-400 q-px-md q-pt-sm q-pb-xs')
                with ui.row().classes('q-px-md q-pb-sm gap-1'):
                    for hex_color, name in CARD_COLORS:
                        btn = ui.button(on_click=lambda c=hex_color: self._set_color(c)) \
                            .props('round dense size="xs"') \
                            .style(f'background-color: {hex_color} !important') \
                            .tooltip(name)
                        if hex_color == self.color:
                            btn.props('icon="check"')

                ui.separator()
                with ui.element('div').classes('q-px-md q-py-sm'):
                    ui.checkbox(
                        'Predefined spawn time',
                        value=self.use_predefined,
                        on_change=lambda e: self._toggle_predefined(e.value),
                    ).classes('text-white text-xs')

                if channels:
                    ui.separator()
                    ui.label('Move to').classes('text-xs text-zinc-400 q-px-md q-pt-sm q-pb-xs')
                    for ch in channels:
                        ui.menu_item(ch, on_click=lambda c=ch: self._set_channel(c)) \
                            .classes('q-py-sm')

                ui.separator()
                ui.menu_item('Delete', on_click=self._on_remove) \
                    .classes('text-red-400 q-py-sm')

            ui.select(
                options=self.store.get_spawns_for_location(self._server, self.location) or self.store.get_spawns(),
                value=self.selected_spawn,
                label='Spawn',
                on_change=lambda e: self._on_spawn_change(e.value),
                with_input=True,
                new_value_mode='add-unique',
            ).classes('w-full').props('dark outlined dense')

            self._resp_time_label = ui.label('').classes(
                'text-[10px] text-center w-full text-amber-400 leading-tight'
            )
            self._update_resp_time_label()

            elapsed_text = '00:00'
            if self.is_running and self.start_time:
                elapsed_text = format_seconds((datetime.now() - self.start_time).total_seconds())
            self._elapsed_label = ui.label(elapsed_text).classes(
                'text-3xl font-mono text-center w-full q-my-xs'
            )

            hint = self._expected_source_hint()
            hint_text = f' ({hint})' if hint else ''
            with ui.row().classes('w-full items-center justify-center gap-0 q-mb-xs'):
                ui.label('Expected:').classes('text-[10px] text-indigo-300')
                self._expected_input = ui.input(
                    value=self._expected_display_value(),
                    placeholder='MM:SS',
                    on_change=lambda e: self._on_expected_input(e.value),
                ).props('dark dense borderless input-class="text-center text-indigo-300"') \
                    .classes('w-14 text-[10px]').style('padding: 0;')
                if hint:
                    ui.label(hint_text).classes('text-[10px] text-zinc-500')

            ui.timer(1.0, self._update_display, active=self.is_running)

            with ui.row().classes('w-full justify-center gap-1'):
                if self.is_running:
                    if self.confirming_stop:
                        ui.button(
                            'Sure?', icon='warning',
                            on_click=self._confirm_discard,
                        ).props('color="amber" unelevated').classes(BTN_CLASSES)
                    else:
                        ui.button(
                            'Stop', icon='stop',
                            on_click=self._stop_pressed,
                        ).props('color="negative" outline').classes(BTN_CLASSES)

                    self._revert_timer = ui.timer(
                        5.0, self._revert_stop_button,
                        active=self.confirming_stop, once=True,
                    )
                else:
                    ui.button('Start', icon='play_arrow', on_click=self._start) \
                        .props('color="positive" outline').classes(BTN_CLASSES)

                ui.button('Record', icon='flag', on_click=self._record_interval) \
                    .props('color="primary"').classes(BTN_CLASSES) \
                    .bind_enabled_from(self, 'is_running')

    def persist(self):
        if self.db_id is None:
            return
        self.store.update_card(
            self.db_id,
            channel=self.channel or 'Main',
            spawn_name=self.selected_spawn,
            color=self.color,
            expected_override=self.expected_override,
            use_predefined=self.use_predefined,
        )

    def _set_color(self, hex_color: str):
        self.color = hex_color
        self.persist()
        self._on_record()

    def _set_channel(self, name: str):
        self.channel = name.strip() or None
        self.persist()
        self._on_record()

    def _toggle_predefined(self, value: bool):
        self.use_predefined = value
        self.expected_override = None
        self.persist()
        self._on_record()

    def _on_expected_input(self, text: str):
        secs = parse_time_input(text)
        if secs is not None:
            self.expected_override = secs
            self.persist()

    def _on_spawn_change(self, value):
        self.selected_spawn = value
        if value and value not in self.store.get_spawns():
            self.store.add_spawn(value)
        if value:
            self.store.link_spawn_to_location(value, self._server, self.location)
        self.persist()
        self._update_resp_time_label()
        if self._expected_input:
            self._expected_input.set_value(self._expected_display_value())

    def _update_display(self):
        if self.is_running and self.start_time and self._elapsed_label:
            elapsed = (datetime.now() - self.start_time).total_seconds()
            self._elapsed_label.set_text(format_seconds(elapsed))
            self._check_blink_alert(elapsed)

    def _check_blink_alert(self, elapsed: float):
        if not self._card_el or not self.store.alert_enabled:
            return

        expected = self._get_expected_time()
        if expected is None:
            if self._is_blinking:
                self._card_el.style(remove='animation')
                self._is_blinking = False
            return

        if expected >= self.store.alert_threshold_boundary:
            threshold = self.store.alert_threshold_long
        else:
            threshold = self.store.alert_threshold_short

        diff = expected - elapsed
        should_blink = 0 < diff <= threshold

        if should_blink and not self._is_blinking:
            self._card_el.style(add='animation: card-blink 1s ease-in-out infinite')
            self._is_blinking = True
        elif not should_blink and self._is_blinking:
            self._card_el.style(remove='animation')
            self._is_blinking = False

    def _start(self):
        self.is_running = True
        self.confirming_stop = False
        self.start_time = datetime.now()
        self._on_record()

    def _stop_pressed(self):
        self.confirming_stop = True
        self._on_record()

    def _confirm_discard(self):
        self.confirming_stop = False
        self._reset()
        self._on_record()

    def _revert_stop_button(self):
        if self.confirming_stop:
            self.confirming_stop = False
            self._on_record()

    def _record_interval(self):
        if not self.selected_spawn:
            ui.notify('Select a spawn first', type='warning')
            return
        if not self.start_time:
            return

        elapsed = (datetime.now() - self.start_time).total_seconds()
        self.store.add_record(self.selected_spawn, self._server, self.location, elapsed)
        self.confirming_stop = False
        self._reset()
        self._on_record()

    def _reset(self):
        self.is_running = False
        self.start_time = None

    def _update_resp_time_label(self):
        if not self._resp_time_label:
            return
        if not self.selected_spawn:
            self._resp_time_label.set_text('')
            self._resp_time_label.set_visibility(False)
            return
        t = self.store.get_spawn_time(self.selected_spawn)
        if t is None:
            self._resp_time_label.set_text('')
            self._resp_time_label.set_visibility(False)
        else:
            self._resp_time_label.set_text(f'resp: {format_seconds(t)}')
            self._resp_time_label.set_visibility(True)
