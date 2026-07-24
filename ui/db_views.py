from nicegui import ui

from data_store import DataStore, format_seconds, parse_time_input

ACTIONS_SLOT_EDIT_DELETE = r'''
    <q-td :props="props">
        <q-btn @click="$parent.$emit('edit-row', props.row)"
               icon="edit" flat dense color="primary" size="sm" />
        <q-btn @click="$parent.$emit('delete', props.row)"
               icon="delete" flat dense color="negative" size="sm" />
    </q-td>
'''

ACTIONS_SLOT_DELETE_ONLY = r'''
    <q-td :props="props">
        <q-btn @click="$parent.$emit('delete', props.row)"
               icon="delete" flat dense color="negative" size="sm" />
    </q-td>
'''


def db_editable_list(store: DataStore, table_name: str, col: str, add_fn, remove_fn):
    col_filter = {'value': ''}
    label = col.capitalize()

    with ui.row().classes('w-full gap-0 q-mb-none no-wrap'):
        def on_filter(e):
            col_filter['value'] = e.value or ''
            render.refresh()
        ui.input(placeholder=label, on_change=on_filter) \
            .props('dark outlined dense clearable').style('width: 90%')
        ui.element('div').style('width: 10%')

    @ui.refreshable
    def render():
        ft = col_filter['value'].lower()
        rows = store.get_table_rows(table_name, col)
        if ft:
            rows = [r for r in rows if ft in r[col].lower()]

        columns = [
            {'name': col, 'label': label, 'field': col, 'sortable': True, 'align': 'left',
             'style': 'width: 90%'},
            {'name': 'actions', 'label': '', 'field': 'actions', 'align': 'center',
             'style': 'width: 10%'},
        ]
        table = ui.table(columns=columns, rows=rows, row_key='rowid') \
            .classes('w-full').style('table-layout: fixed')

        table.add_slot('body-cell-actions', ACTIONS_SLOT_EDIT_DELETE)

        def on_edit_row(e):
            old_val = e.args[col]
            with ui.dialog() as dialog, ui.card().classes('bg-zinc-800 text-white w-80'):
                ui.label(f'Edit {label}').classes('text-subtitle1 q-mb-sm')
                name_input = ui.input(label, value=old_val).props('dark outlined dense autofocus').classes('w-full')

                with ui.row().classes('w-full justify-end q-mt-sm'):
                    ui.button('Cancel', on_click=dialog.close).props('flat')

                    def save():
                        new_val = name_input.value.strip()
                        if new_val and new_val != old_val:
                            store.rename_entry(table_name, col, old_val, new_val)
                            render.refresh()
                        dialog.close()

                    ui.button('Save', on_click=save)
            dialog.open()

        def on_delete(e):
            remove_fn(e.args[col])
            render.refresh()

        table.on('edit-row', on_edit_row)
        table.on('delete', on_delete)

    render()

    with ui.row().classes('w-full gap-0 items-end no-wrap'):
        new_input = ui.input(placeholder=label).props('dark outlined dense').style('width: 90%')

        def add():
            name = new_input.value.strip()
            if name:
                add_fn(name)
                new_input.set_value('')
                render.refresh()

        with ui.element('div').style('width: 10%; display: flex; justify-content: center;'):
            ui.button(icon='add', on_click=add).props('round dense').classes('bg-indigo-600 text-white')


def db_spawns_full(store: DataStore):
    col_filters = {}
    INPUT_PROPS = 'dark outlined dense clearable'

    COL_W = {'server': '15%', 'location': '17%', 'category': '13%',
             'spawn_name': '19%', 'predefined': '14%', 'calculated': '14%', 'actions': '8%'}

    COLUMNS = [
        {'name': 'server', 'label': 'Server', 'field': 'server', 'sortable': True, 'align': 'left',
         'style': f'width: {COL_W["server"]}'},
        {'name': 'location', 'label': 'Location', 'field': 'location', 'sortable': True, 'align': 'left',
         'style': f'width: {COL_W["location"]}'},
        {'name': 'category', 'label': 'Category', 'field': 'category', 'sortable': True, 'align': 'left',
         'style': f'width: {COL_W["category"]}'},
        {'name': 'spawn_name', 'label': 'Spawn', 'field': 'spawn_name', 'sortable': True, 'align': 'left',
         'style': f'width: {COL_W["spawn_name"]}'},
        {'name': 'predefined', 'label': 'Predefined time', 'field': 'predefined', 'sortable': True, 'align': 'left',
         'style': f'width: {COL_W["predefined"]}'},
        {'name': 'calculated', 'label': 'Calculated time', 'field': 'calculated', 'sortable': True, 'align': 'left',
         'style': f'width: {COL_W["calculated"]}'},
        {'name': 'actions', 'label': '', 'field': 'actions', 'align': 'center',
         'style': f'width: {COL_W["actions"]}'},
    ]

    COL_FIELDS = [('server', 'Server'), ('location', 'Location'), ('category', 'Category'),
                  ('spawn_name', 'Spawn'), ('predefined', 'Pred. time'), ('calculated', 'Calc. time')]

    with ui.row().classes('w-full gap-0 q-mb-none no-wrap'):
        for fk, label in COL_FIELDS:
            def make_filter(col):
                def on_change(e):
                    col_filters[col] = e.value or ''
                    render.refresh()
                return on_change
            ui.input(placeholder=label, on_change=make_filter(fk)) \
                .props(INPUT_PROPS).style(f'width: {COL_W[fk]}')

    @ui.refreshable
    def render():
        raw = store.get_spawn_location_details()

        rows = []
        for r in raw:
            avg = store.get_average(r['spawn_name'], r['server'], r['location'])
            row = {
                'spawn_name': r['spawn_name'],
                'server': r['server'],
                'location': r['location'],
                'category': r['category'],
                'predefined': format_seconds(r['resp_time']) if r['resp_time'] else '-',
                'calculated': format_seconds(avg) if avg else '-',
                '_key': f"{r['spawn_name']}|{r['server']}|{r['location']}",
            }
            skip = False
            for col, fv in col_filters.items():
                if fv and fv.lower() not in str(row.get(col, '')).lower():
                    skip = True
                    break
            if not skip:
                rows.append(row)

        table = ui.table(columns=COLUMNS, rows=rows, row_key='_key') \
            .classes('w-full').style('table-layout: fixed')

        table.add_slot('body-cell-actions', ACTIONS_SLOT_EDIT_DELETE)

        def on_edit_row(e):
            _open_spawn_edit_dialog(store, e.args, render.refresh)

        def on_delete(e):
            store.unlink_spawn_from_location(e.args['spawn_name'], e.args['server'], e.args['location'])
            render.refresh()

        table.on('edit-row', on_edit_row)
        table.on('delete', on_delete)

        if not rows:
            ui.label('No spawn-location mappings.').classes('text-zinc-500 italic q-mt-sm')

    render()

    with ui.row().classes('w-full gap-0 items-end no-wrap'):
        new_server = ui.select(options=store.get_servers(), label='Server') \
            .props('dark outlined dense').style(f'width: {COL_W["server"]}')
        new_loc = ui.select(options=store.get_locations(), label='Location') \
            .props('dark outlined dense').style(f'width: {COL_W["location"]}')
        new_cat = ui.select(options=store.get_categories(), value='Other', label='Category') \
            .props('dark outlined dense').style(f'width: {COL_W["category"]}')
        new_spawn = ui.select(options=store.get_spawns(), label='Spawn', with_input=True,
                              new_value_mode='add-unique').props('dark outlined dense') \
            .style(f'width: {COL_W["spawn_name"]}')
        new_rt = ui.input(label='Predefined time', placeholder='MM:SS') \
            .props('dark outlined dense').style(f'width: {COL_W["predefined"]}')

        def add_entry():
            spawn = new_spawn.value
            srv = new_server.value
            loc = new_loc.value
            if spawn and srv and loc:
                if spawn not in store.get_spawns():
                    store.add_spawn(spawn, new_cat.value)
                else:
                    store.set_spawn_category(spawn, new_cat.value)
                rt = parse_time_input(new_rt.value)
                if rt:
                    store.set_spawn_time(spawn, rt)
                store.link_spawn_to_location(spawn, srv, loc)
                render.refresh()

        ui.button(icon='add', on_click=add_entry).props('round dense') \
            .classes('bg-indigo-600 text-white')


def _open_spawn_edit_dialog(store: DataStore, row: dict, refresh_fn):
    old = dict(row)

    with ui.dialog() as dialog, ui.card().classes('bg-zinc-800 text-white w-96'):
        ui.label('Edit Spawn Entry').classes('text-subtitle1 q-mb-sm')

        srv_input = ui.input('Server', value=old['server']).props('dark outlined dense').classes('w-full')
        loc_input = ui.input('Location', value=old['location']).props('dark outlined dense').classes('w-full')
        cat_input = ui.select(
            options=store.get_categories(),
            value=old['category'], label='Category',
        ).props('dark outlined dense').classes('w-full')
        name_input = ui.input('Spawn', value=old['spawn_name']).props('dark outlined dense').classes('w-full')
        rt_input = ui.input('Predefined time (MM:SS)',
                            value=old['predefined'] if old['predefined'] != '-' else '') \
            .props('dark outlined dense').classes('w-full')

        with ui.row().classes('w-full justify-end q-mt-sm'):
            ui.button('Cancel', on_click=dialog.close).props('flat')

            def save():
                new_name = name_input.value.strip()
                new_srv = srv_input.value.strip()
                new_loc = loc_input.value.strip()
                new_cat = cat_input.value
                new_rt = parse_time_input(rt_input.value)

                if not new_name or not new_srv or not new_loc:
                    ui.notify('Server, Location, and Spawn are required', type='warning')
                    return

                if new_name != old['spawn_name'] or new_srv != old['server'] or new_loc != old['location']:
                    store.update_spawn_location(
                        old['spawn_name'], old['server'], old['location'],
                        new_name, new_srv, new_loc)
                    if not store.spawn_exists(new_name):
                        store.add_spawn(new_name, new_cat)
                    if new_name != old['spawn_name']:
                        store.rename_spawn(old['spawn_name'], new_name)

                store.set_spawn_category(new_name, new_cat)
                store.set_spawn_time(new_name, new_rt)
                ui.notify(f'Saved {new_name}', type='positive')
                dialog.close()
                refresh_fn()

            ui.button('Save', on_click=save)

    dialog.open()
