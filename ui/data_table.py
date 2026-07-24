from nicegui import ui

from data_store import DataStore, format_seconds
from ui.db_views import ACTIONS_SLOT_DELETE_ONLY

COL_W = {'server': '18%', 'spawn_name': '20%', 'location': '18%',
         'interval': '15%', 'recorded_at': '22%', 'actions': '7%'}

COLUMNS = [
    {'name': 'server', 'label': 'Server', 'field': 'server', 'sortable': True, 'align': 'left',
     'style': f'width: {COL_W["server"]}'},
    {'name': 'location', 'label': 'Location', 'field': 'location', 'sortable': True, 'align': 'left',
     'style': f'width: {COL_W["location"]}'},
    {'name': 'spawn_name', 'label': 'Spawn', 'field': 'spawn_name', 'sortable': True, 'align': 'left',
     'style': f'width: {COL_W["spawn_name"]}'},
    {'name': 'interval', 'label': 'Interval', 'field': 'interval_display', 'sortable': True, 'align': 'left',
     'style': f'width: {COL_W["interval"]}'},
    {'name': 'recorded_at', 'label': 'Recorded At', 'field': 'recorded_at', 'sortable': True, 'align': 'left',
     'style': f'width: {COL_W["recorded_at"]}'},
    {'name': 'actions', 'label': '', 'field': 'actions', 'align': 'center',
     'style': f'width: {COL_W["actions"]}'},
]

FILTER_FIELDS = [('server', 'Server'), ('location', 'Location'), ('spawn_name', 'Spawn'),
                 ('interval_display', 'Interval'), ('recorded_at', 'Recorded At')]


def setup_data_table(store: DataStore):
    col_filters = {}

    # Per-column filters
    with ui.row().classes('w-full gap-0 q-mb-none no-wrap'):
        for fk, label in FILTER_FIELDS:
            def make_filter(col):
                def on_change(e):
                    col_filters[col] = e.value or ''
                    render.refresh()
                return on_change
            ui.input(placeholder=label, on_change=make_filter(fk)) \
                .props('dark outlined dense clearable') \
                .style(f'width: {COL_W.get(fk.replace("_display", ""), "16%")}')

    @ui.refreshable
    def render():
        records = store.get_all_records()
        rows = [
            {**r, 'interval_display': format_seconds(r['interval_seconds'])}
            for r in records
        ]

        for col, fv in col_filters.items():
            if fv:
                rows = [r for r in rows if fv.lower() in str(r.get(col, '')).lower()]

        table = ui.table(columns=COLUMNS, rows=rows, row_key='id') \
            .classes('w-full').style('table-layout: fixed')

        table.add_slot('body-cell-actions', ACTIONS_SLOT_DELETE_ONLY)

        def on_delete(e):
            store.delete_record(e.args['id'])
            render.refresh()

        table.on('delete', on_delete)

        if not rows:
            ui.label('No records match.' if col_filters else 'No records yet.') \
                .classes('text-zinc-500 italic q-mt-sm')

    render()
    return render.refresh
