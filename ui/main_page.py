from nicegui import ui

from data_store import DataStore
from ui.spawn_card import SpawnCard, CARD_COLORS
from ui.data_table import setup_data_table
from ui.db_views import db_editable_list, db_spawns_full
from ui.settings_view import settings_section, alert_config_panel

DEFAULT_CHANNEL = 'Main'


def create_main_page(store: DataStore) -> None:
    ui.dark_mode(True)
    ui.colors(primary='#6366f1')

    ui.add_head_html(
        '<script src="https://cdn.jsdelivr.net/npm/sortablejs@1.15.6/Sortable.min.js"></script>'
        '<style>'
        '.sortable-ghost { opacity: 0.3; }'
        '.ch-tab-active { background-color: #6366f1 !important; color: white !important; }'
        '@keyframes card-blink { '
        '0%, 100% { box-shadow: 0 0 0 0 transparent; } '
        '50% { box-shadow: 0 0 12px 4px rgba(251,191,36,0.6); } '
        '}'
        '.nicegui-content { padding: 0 !important; gap: 0 !important; }'
        '.q-page { padding: 0 !important; }'
        'body > div { margin: 0 !important; padding: 0 !important; }'
        '</style>'
    )

    active_cards: dict[tuple[str, str], list[SpawnCard]] = {}
    channel_tabs: dict[tuple[str, str], list[str]] = {}
    servers = store.get_servers()
    locations = store.get_locations()
    selected = {
        'server': servers[0] if servers else None,
        'location': locations[0] if locations else None,
    }
    refresh_data_table = None

    def _key():
        return (selected['server'], selected['location'])

    def _ensure_key():
        key = _key()
        if key not in active_cards:
            _load_cards_for_key(key)
        if key not in channel_tabs:
            saved_channels = store.get_channels_for(key[0], key[1])
            channel_tabs[key] = saved_channels if saved_channels else [DEFAULT_CHANNEL]

    def _load_cards_for_key(key):
        server, location = key
        saved = store.get_cards_for(server, location)
        cards = []
        for row in saved:
            card = SpawnCard(store=store, location=location,
                             on_remove=lambda: None, on_record=lambda: None)
            card.db_id = row['id']
            card.selected_spawn = row['spawn_name']
            card.color = row['color']
            card.channel = row['channel']
            card.expected_override = row['expected_override']
            card.use_predefined = bool(row['use_predefined'])
            card._on_remove = _make_remove(card)
            card._on_record = _make_on_record()
            cards.append(card)
        active_cards[key] = cards

    def _make_remove(c):
        def remove():
            cards = active_cards.get(_key(), [])
            if c in cards:
                cards.remove(c)
            if c.db_id is not None:
                store.delete_card(c.db_id)
            render_timers_content.refresh()
        return remove

    def _make_on_record():
        def on_record():
            render_timers_content.refresh()
            if refresh_data_table:
                refresh_data_table()
        return on_record

    # --- Card management ---

    def add_card(channel: str):
        server = selected['server']
        location = selected['location']
        if not server or not location:
            return
        _ensure_key()
        key = _key()

        sort_order = len(active_cards[key])
        db_id = store.save_card(
            server=server, location=location, channel=channel,
            spawn_name=None, color=CARD_COLORS[0][0],
            expected_override=None, use_predefined=False, sort_order=sort_order,
        )

        card = SpawnCard(store=store, location=location,
                         on_remove=lambda: None, on_record=lambda: None)
        card.channel = channel
        card.db_id = db_id
        card._on_remove = _make_remove(card)
        card._on_record = _make_on_record()

        active_cards[key].append(card)
        render_timers_content.refresh()

    # --- Group management ---

    def add_group():
        _ensure_key()
        groups = channel_tabs[_key()]
        n = len(groups) + 1
        while f'Group {n}' in groups:
            n += 1
        groups.append(f'Group {n}')
        render_timers_content.refresh()

    def delete_group(group_name):
        key = _key()
        groups = channel_tabs.get(key, [])
        if len(groups) <= 1:
            ui.notify('Cannot delete the last group', type='warning')
            return
        groups.remove(group_name)
        for card in active_cards.get(key, []):
            if card.channel == group_name:
                card.channel = groups[0]
                card.persist()
        render_timers_content.refresh()

    def rename_group(old_name):
        with ui.dialog() as dialog, ui.card().classes('bg-zinc-800 text-white'):
            ui.label('Rename Group').classes('text-subtitle1')
            name_input = ui.input('Name', value=old_name).props('dark outlined dense autofocus').classes('w-full')

            def save():
                new_name = name_input.value.strip()
                if new_name and new_name != old_name:
                    key = _key()
                    groups = channel_tabs.get(key, [])
                    idx = groups.index(old_name)
                    groups[idx] = new_name
                    for card in active_cards.get(key, []):
                        if card.channel == old_name:
                            card.channel = new_name
                            card.persist()
                    render_timers_content.refresh()
                dialog.close()

            with ui.row().classes('w-full justify-end q-mt-sm'):
                ui.button('Cancel', on_click=dialog.close).props('flat')
                ui.button('Save', on_click=save)
        dialog.open()

    # --- Timers content (refreshable) ---

    @ui.refreshable
    def render_timers_content():
        server = selected['server']
        location = selected['location']

        if not server:
            ui.label('Add a server in Settings to get started.').classes('text-zinc-500 italic q-mt-lg')
            return
        if not location:
            ui.label('Select a location to view spawn cards.').classes('text-zinc-500 italic q-mt-lg')
            return

        _ensure_key()
        key = _key()
        groups = channel_tabs[key]

        # --- Render each group as a section ---
        for grid_idx, group_name in enumerate(groups):
            other_groups = [g for g in groups if g != group_name]
            ch_cards = [c for c in active_cards[key] if c.channel == group_name]

            # Group header: label (double-click to edit) + separator
            with ui.row().classes('w-full items-center gap-2 q-mt-lg'):
                header_container = ui.element('div').classes('relative')
                with header_container:
                    label_el = ui.label(group_name).classes(
                        'text-sm font-bold text-zinc-400 uppercase tracking-wide cursor-pointer'
                    )
                    edit_input = ui.input(value=group_name).props(
                        'dark dense borderless input-class="text-sm font-bold text-zinc-400 uppercase tracking-wide"'
                    ).classes('hidden')

                    def make_inline_edit(gname, lbl, inp):
                        def start_edit():
                            lbl.classes(add='hidden')
                            inp.classes(remove='hidden')
                            inp.run_method('focus')
                            inp.run_method('select')

                        def finish_edit():
                            new_name = inp.value.strip()
                            if new_name and new_name != gname:
                                k = _key()
                                grps = channel_tabs.get(k, [])
                                if new_name not in grps:
                                    idx = grps.index(gname)
                                    grps[idx] = new_name
                                    for card in active_cards.get(k, []):
                                        if card.channel == gname:
                                            card.channel = new_name
                                            card.persist()
                                    render_timers_content.refresh()
                                    return
                            inp.classes(add='hidden')
                            lbl.classes(remove='hidden')

                        lbl.on('dblclick', start_edit)
                        inp.on('keydown.enter', lambda: finish_edit())
                        inp.on('blur', lambda: finish_edit())

                    make_inline_edit(group_name, label_el, edit_input)

                    with ui.menu().props('context-menu'):
                        ui.menu_item('Delete', on_click=lambda g=group_name: delete_group(g)) \
                            .classes('text-red-400 q-py-sm')

                ui.separator().classes('flex-grow bg-zinc-600')

            # Cards row
            container_class = f'card-grid card-grid-{grid_idx}'
            card_container = ui.element('div').classes(
                f'flex flex-wrap gap-4 items-start w-full {container_class} q-mt-sm'
            )
            with card_container:
                for card in ch_cards:
                    with ui.element('div').classes('sortable-card cursor-grab'):
                        card.render(server=server, channels=other_groups)
                with ui.element('div').classes('add-btn-wrap'):
                    ui.button(icon='add', on_click=lambda g=group_name: add_card(g)) \
                        .props('round size="lg"').classes('bg-zinc-700 text-white')

            # Card reorder via SortableJS
            def make_card_sort_handler(grp):
                def handle(e):
                    try:
                        old_idx = e.args[0]
                        new_idx = e.args[1]
                        ch_list = [c for c in active_cards.get(key, []) if c.channel == grp]
                        if ch_list and 0 <= old_idx < len(ch_list) and 0 <= new_idx < len(ch_list) and old_idx != new_idx:
                            all_cards = active_cards[key]
                            card_to_move = ch_list[old_idx]
                            target_card = ch_list[new_idx]
                            all_cards.remove(card_to_move)
                            target_pos = all_cards.index(target_card)
                            if old_idx < new_idx:
                                target_pos += 1
                            all_cards.insert(target_pos, card_to_move)
                    except (IndexError, TypeError, ValueError):
                        pass
                return handle

            card_container.on('sortcomplete', make_card_sort_handler(group_name),
                              ['detail.oldIndex', 'detail.newIndex'])

            ui.run_javascript(f'''
                setTimeout(() => {{
                    const el = document.querySelector('.card-grid-{grid_idx}');
                    if (el) {{
                        if (el._sortable) el._sortable.destroy();
                        el._sortable = new Sortable(el, {{
                            animation: 150,
                            ghostClass: "sortable-ghost",
                            draggable: ".sortable-card",
                            onEnd: function(evt) {{
                                el.dispatchEvent(new CustomEvent('sortcomplete', {{
                                    detail: {{oldIndex: evt.oldIndex, newIndex: evt.newIndex}}
                                }}));
                            }}
                        }});
                    }}
                }}, 500);
            ''')

        # Add group button at the bottom
        ui.button('Add Group', icon='add', on_click=add_group) \
            .props('outline no-caps size="sm"').classes('text-zinc-400 q-mt-lg')

    # --- Page layout ---

    ui.add_head_html('''<style>
        .nav-tabs .q-tab__label { display: none; }
        .nav-tabs { border-right: 1px solid #3f3f46; height: 100vh; position: fixed; left: 0; top: 0; z-index: 10; width: 48px; }
        .nav-tabs .q-tab { min-height: 48px; padding: 0; }
        .nav-tabs .q-tabs__content { justify-content: flex-start !important; }
        .main-content { margin-left: 48px; width: calc(100vw - 48px); max-width: calc(100vw - 48px); overflow-x: hidden; box-sizing: border-box; }
        .main-content * { max-width: 100%; box-sizing: border-box; }
        .main-content .q-table { width: 100% !important; table-layout: fixed; }
        .q-tab-panels { overflow: visible; }
        .q-tab-panel { padding: 0 !important; }
        .db-tabs .q-tab { border-bottom: 1px solid #3f3f46; }
        html, body { overflow-x: hidden; }
    </style>''')

    with ui.element('div').classes('w-full min-h-screen'):
        with ui.tabs().props('vertical').classes(
            'bg-zinc-800 text-white w-12 min-w-0 nav-tabs'
        ) as nav_tabs:
            timers_tab = ui.tab('timers', icon='timer').tooltip('Timers')
            db_tab = ui.tab('database', icon='table_chart').tooltip('Database')
            settings_tab = ui.tab('settings', icon='settings').tooltip('Settings')

        with ui.tab_panels(nav_tabs, value=timers_tab) \
                .classes('bg-transparent main-content'):

            with ui.tab_panel(timers_tab).style('padding: 16px 16px 16px 40px !important'):
                with ui.row().classes('w-full items-center gap-4 q-mb-md'):
                    ui.select(
                        options=store.get_servers(),
                        value=selected['server'],
                        label='Server',
                        on_change=lambda e: _on_server_change(e.value),
                    ).classes('min-w-[200px]').props('dark outlined')

                    ui.select(
                        options=store.get_locations(),
                        value=selected['location'],
                        label='Location',
                        on_change=lambda e: _on_location_change(e.value),
                    ).classes('min-w-[200px]').props('dark outlined')
                render_timers_content()

            with ui.tab_panel(db_tab):
                with ui.tabs().classes('w-full db-tabs').props('dense') as db_tabs:
                    db_records_tab = ui.tab('Records')
                    db_servers_tab = ui.tab('Servers')
                    db_locations_tab = ui.tab('Locations')
                    db_spawns_tab = ui.tab('Spawns')

                with ui.tab_panels(db_tabs, value=db_records_tab) \
                        .classes('w-full bg-transparent q-pa-sm'):
                    with ui.tab_panel(db_records_tab).classes('q-pa-sm'):
                        refresh_data_table = setup_data_table(store)
                    with ui.tab_panel(db_servers_tab).classes('q-pa-sm'):
                        db_editable_list(store, 'servers', 'name',
                                         store.add_server, store.remove_server)
                    with ui.tab_panel(db_locations_tab).classes('q-pa-sm'):
                        db_editable_list(store, 'locations', 'name',
                                         store.add_location, store.remove_location)
                    with ui.tab_panel(db_spawns_tab).classes('q-pa-sm'):
                        db_spawns_full(store)

            with ui.tab_panel(settings_tab).style('padding: 16px 16px 16px 40px !important'):
                with ui.column().classes('w-full max-w-2xl gap-4'):
                    ui.label('Settings').classes('text-h5 text-white')
                    settings_section('Alerts', lambda: alert_config_panel(store))

    def _on_server_change(value):
        selected['server'] = value
        render_timers_content.refresh()

    def _on_location_change(value):
        selected['location'] = value
        render_timers_content.refresh()
