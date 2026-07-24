from nicegui import ui

from data_store import DataStore, format_seconds, parse_time_input


def settings_section(title: str, content_fn):
    with ui.card().classes('w-full bg-zinc-800 text-white'):
        ui.label(title).classes('text-subtitle1 font-bold q-mb-sm')
        ui.separator().classes('bg-zinc-600 q-mb-sm')
        content_fn()


def alert_config_panel(store: DataStore):
    def _toggle_alert(e):
        store.alert_enabled = e.value
        store.save_alert_settings()

    ui.switch('Enable blink alerts', value=store.alert_enabled,
              on_change=_toggle_alert) \
        .classes('text-white')

    ui.label('Blink threshold for long spawns (avg >= boundary)') \
        .classes('text-xs text-zinc-400 q-mt-md')
    long_input = ui.input(
        'Long threshold',
        value=format_seconds(store.alert_threshold_long),
        placeholder='MM:SS',
    ).props('dark outlined dense').classes('w-full')

    ui.label('Blink threshold for short spawns (avg < boundary)') \
        .classes('text-xs text-zinc-400 q-mt-sm')
    short_input = ui.input(
        'Short threshold',
        value=format_seconds(store.alert_threshold_short),
        placeholder='MM:SS',
    ).props('dark outlined dense').classes('w-full')

    ui.label('Boundary between short and long') \
        .classes('text-xs text-zinc-400 q-mt-sm')
    boundary_input = ui.input(
        'Boundary',
        value=format_seconds(store.alert_threshold_boundary),
        placeholder='MM:SS',
    ).props('dark outlined dense').classes('w-full')

    def save_alerts():
        long_val = parse_time_input(long_input.value)
        short_val = parse_time_input(short_input.value)
        boundary_val = parse_time_input(boundary_input.value)
        if long_val is not None:
            store.alert_threshold_long = long_val
        if short_val is not None:
            store.alert_threshold_short = short_val
        if boundary_val is not None:
            store.alert_threshold_boundary = boundary_val
        store.save_alert_settings()
        ui.notify('Alert settings saved', type='positive')

    ui.button('Save', on_click=save_alerts, icon='check') \
        .classes('q-mt-md').props('color="primary"')
