from datetime import datetime

from nicegui import ui

from data_store import format_seconds
from ui.spawn_card import CARD_COLORS, BTN_CLASSES


class PortableCard:
    def __init__(self, store, on_remove, on_refresh):
        self.store = store
        self.selected_spawn: str | None = None
        self.is_running = False
        self.confirming_stop = False
        self.start_time: datetime | None = None
        self.paused_elapsed: float = 0.0
        self.color: str = CARD_COLORS[0][0]
        self.channel: str | None = None
        self.last_time: float | None = None
        self.card_id: int | None = None
        self._on_remove = on_remove
        self._on_refresh = on_refresh
        self._elapsed_label = None
        self._last_label = None

    @property
    def is_paused(self) -> bool:
        return not self.is_running and self.paused_elapsed > 0

    def _total_elapsed(self) -> float:
        elapsed = self.paused_elapsed
        if self.is_running and self.start_time:
            elapsed += (datetime.now() - self.start_time).total_seconds()
        return elapsed

    def render(self, channels: list[str] | None = None):
        card_el = ui.card().classes('w-[16rem] text-white') \
            .style(f'background-color: {self.color}') \
            .props('class="q-pa-sm"')

        with card_el:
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

                if channels:
                    ui.separator()
                    ui.label('Move to').classes('text-xs text-zinc-400 q-px-md q-pt-sm q-pb-xs')
                    for ch in channels:
                        ui.menu_item(ch, on_click=lambda c=ch: self._set_channel(c)) \
                            .classes('q-py-sm')

                ui.separator()
                ui.menu_item('Restore defaults', on_click=self._restore_defaults) \
                    .classes('q-py-sm')
                ui.menu_item('Delete', on_click=self._on_remove) \
                    .classes('text-red-400 q-py-sm')

            ui.input(
                value=self.selected_spawn or '',
                label='Spawn',
                on_change=lambda e: self._on_spawn_change(e.value),
            ).classes('w-full').props('dark outlined dense')

            self._elapsed_label = ui.label(format_seconds(self._total_elapsed())).classes(
                'text-3xl font-mono text-center w-full q-my-xs'
            )

            last_text = format_seconds(self.last_time) if self.last_time else '-'
            with ui.row().classes('w-full items-center justify-center gap-1 q-mb-xs'):
                ui.label('Last:').classes('text-sm text-indigo-300')
                self._last_label = ui.label(last_text).classes('text-sm font-mono text-indigo-300')

            ui.timer(1.0, self._update_display, active=self.is_running)

            with ui.row().classes('w-full justify-center gap-1'):
                if self.is_running:
                    ui.button('Pause', icon='pause',
                              on_click=self._pause) \
                        .props('color="warning" outline').classes(BTN_CLASSES)
                    if self.confirming_stop:
                        ui.button('Sure?', icon='warning',
                                  on_click=self._confirm_reset) \
                            .props('color="amber" unelevated').classes(BTN_CLASSES)
                    else:
                        ui.button('Stop', icon='stop',
                                  on_click=self._stop_pressed) \
                            .props('color="negative" outline').classes(BTN_CLASSES)
                    self._revert_timer = ui.timer(
                        5.0, self._revert_stop_button,
                        active=self.confirming_stop, once=True,
                    )
                elif self.is_paused:
                    ui.button('Resume', icon='play_arrow',
                              on_click=self._resume) \
                        .props('color="positive" outline').classes(BTN_CLASSES)
                    if self.confirming_stop:
                        ui.button('Sure?', icon='warning',
                                  on_click=self._confirm_reset) \
                            .props('color="amber" unelevated').classes(BTN_CLASSES)
                    else:
                        ui.button('Stop', icon='stop',
                                  on_click=self._stop_pressed) \
                            .props('color="negative" outline').classes(BTN_CLASSES)
                    self._revert_timer = ui.timer(
                        5.0, self._revert_stop_button,
                        active=self.confirming_stop, once=True,
                    )
                else:
                    ui.button('Start', icon='play_arrow', on_click=self._start) \
                        .props('color="positive" outline').classes(BTN_CLASSES)

    def persist(self):
        if self.card_id is None:
            return
        self.store.update_card(
            self.card_id,
            channel=self.channel or 'Main',
            spawn_name=self.selected_spawn,
            color=self.color,
            last_time=self.last_time,
        )

    def _set_color(self, hex_color: str):
        self.color = hex_color
        self.persist()
        self._on_refresh()

    def _set_channel(self, name: str):
        self.channel = name.strip() or None
        self.persist()
        self._on_refresh()

    def _restore_defaults(self):
        self.selected_spawn = None
        self.color = CARD_COLORS[0][0]
        self.last_time = None
        self.is_running = False
        self.confirming_stop = False
        self.start_time = None
        self.paused_elapsed = 0.0
        self.persist()
        self._on_refresh()

    def _on_spawn_change(self, value: str):
        self.selected_spawn = value.strip() or None
        self.persist()

    def _update_display(self):
        if self.is_running and self._elapsed_label:
            self._elapsed_label.set_text(format_seconds(self._total_elapsed()))

    def _start(self):
        self.is_running = True
        self.confirming_stop = False
        self.paused_elapsed = 0.0
        self.start_time = datetime.now()
        self._on_refresh()

    def _pause(self):
        self.paused_elapsed = self._total_elapsed()
        self.is_running = False
        self.start_time = None
        self.confirming_stop = False
        self._on_refresh()

    def _resume(self):
        self.is_running = True
        self.confirming_stop = False
        self.start_time = datetime.now()
        self._on_refresh()

    def _stop_pressed(self):
        self.confirming_stop = True
        self._on_refresh()

    def _confirm_reset(self):
        self.last_time = self._total_elapsed()
        self.persist()
        self.confirming_stop = False
        self.is_running = False
        self.start_time = None
        self.paused_elapsed = 0.0
        self._on_refresh()

    def _revert_stop_button(self):
        if self.confirming_stop:
            self.confirming_stop = False
            self._on_refresh()
