from nicegui import ui

from ui.portable_card import PortableCard
from ui.spawn_card import CARD_COLORS
from ui.settings_view import settings_section, alert_config_panel

DEFAULT_CHANNEL = 'Main'


def create_portable_page(store) -> None:
    ui.dark_mode(True)
    ui.colors(primary='#6366f1')

    ui.add_head_html(
        '<script src="https://cdn.jsdelivr.net/npm/sortablejs@1.15.6/Sortable.min.js"></script>'
        '<style>'
        '.sortable-ghost { opacity: 0.3; }'
        '@keyframes card-blink { '
        '0%, 100% { box-shadow: 0 0 0 0 transparent; } '
        '50% { box-shadow: 0 0 12px 4px rgba(251,191,36,0.6); } '
        '}'
        '.nicegui-content { padding: 0 !important; gap: 0 !important; }'
        '.q-page { padding: 0 !important; }'
        'body > div { margin: 0 !important; padding: 0 !important; }'
        '</style>'
    )

    active_cards: list[PortableCard] = []
    groups: list[str] = store.get_groups()

    def _load_cards():
        active_cards.clear()
        for row in store.get_all_cards():
            card = PortableCard(store=store, on_remove=lambda: None, on_refresh=lambda: None)
            card.card_id = row['id']
            card.selected_spawn = row.get('spawn_name')
            card.color = row.get('color', CARD_COLORS[0][0])
            card.channel = row.get('channel', DEFAULT_CHANNEL)
            card.last_time = row.get('last_time')
            card._on_remove = _make_remove(card)
            card._on_refresh = _make_on_refresh()
            active_cards.append(card)

    def _make_remove(c):
        def remove():
            if c in active_cards:
                active_cards.remove(c)
            if c.card_id is not None:
                store.delete_card(c.card_id)
            render_timers.refresh()
        return remove

    def _make_on_refresh():
        def on_refresh():
            render_timers.refresh()
        return on_refresh

    def add_card(channel: str):
        sort_order = len(active_cards)
        card_id = store.save_card(
            channel=channel, spawn_name=None, color=CARD_COLORS[0][0],
            last_time=None, sort_order=sort_order,
        )
        card = PortableCard(store=store, on_remove=lambda: None, on_refresh=lambda: None)
        card.channel = channel
        card.card_id = card_id
        card._on_remove = _make_remove(card)
        card._on_refresh = _make_on_refresh()
        active_cards.append(card)
        render_timers.refresh()

    # --- Group management ---

    def add_group():
        n = len(groups) + 1
        while f'Group {n}' in groups:
            n += 1
        groups.append(f'Group {n}')
        store.save_groups(groups)
        render_timers.refresh()

    def delete_group(group_name):
        if len(groups) <= 1:
            ui.notify('Cannot delete the last group', type='warning')
            return
        groups.remove(group_name)
        for card in active_cards:
            if card.channel == group_name:
                card.channel = groups[0]
                card.persist()
        store.save_groups(groups)
        render_timers.refresh()

    # --- Timers content ---

    @ui.refreshable
    def render_timers():
        for grid_idx, group_name in enumerate(groups):
            other_groups = [g for g in groups if g != group_name]
            ch_cards = [c for c in active_cards if c.channel == group_name]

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
                                if new_name not in groups:
                                    idx = groups.index(gname)
                                    groups[idx] = new_name
                                    for card in active_cards:
                                        if card.channel == gname:
                                            card.channel = new_name
                                            card.persist()
                                    store.save_groups(groups)
                                    render_timers.refresh()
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

            container_class = f'card-grid card-grid-{grid_idx}'
            card_container = ui.element('div').classes(
                f'flex flex-wrap gap-4 items-start w-full {container_class} q-mt-sm'
            )
            with card_container:
                for card in ch_cards:
                    with ui.element('div').classes('sortable-card cursor-grab'):
                        card.render(channels=other_groups)
                with ui.element('div').classes('add-btn-wrap'):
                    ui.button(icon='add', on_click=lambda g=group_name: add_card(g)) \
                        .props('round size="lg"').classes('bg-zinc-700 text-white')

            def make_card_sort_handler(grp):
                def handle(e):
                    try:
                        old_idx = e.args[0]
                        new_idx = e.args[1]
                        ch_list = [c for c in active_cards if c.channel == grp]
                        if ch_list and 0 <= old_idx < len(ch_list) and 0 <= new_idx < len(ch_list) and old_idx != new_idx:
                            card_to_move = ch_list[old_idx]
                            target_card = ch_list[new_idx]
                            active_cards.remove(card_to_move)
                            target_pos = active_cards.index(target_card)
                            if old_idx < new_idx:
                                target_pos += 1
                            active_cards.insert(target_pos, card_to_move)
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
        .q-tab-panels { overflow: visible; }
        .q-tab-panel { padding: 0 !important; }
        html, body { overflow-x: hidden; }
    </style>''')

    _load_cards()

    with ui.element('div').classes('w-full min-h-screen'):
        with ui.tabs().props('vertical').classes(
            'bg-zinc-800 text-white w-12 min-w-0 nav-tabs'
        ) as nav_tabs:
            timers_tab = ui.tab('timers', icon='timer').tooltip('Timers')
            settings_tab = ui.tab('settings', icon='settings').tooltip('Settings')

        with ui.tab_panels(nav_tabs, value=timers_tab) \
                .classes('bg-transparent main-content'):

            with ui.tab_panel(timers_tab).style('padding: 16px 16px 16px 40px !important'):
                render_timers()

            with ui.tab_panel(settings_tab).style('padding: 16px 16px 16px 40px !important'):
                with ui.column().classes('w-full max-w-2xl gap-4'):
                    ui.label('Settings').classes('text-h5 text-white')
                    settings_section('Alerts', lambda: alert_config_panel(store))
