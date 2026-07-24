import argparse

from nicegui import ui

from data_store import DataStore
from ui.main_page import create_main_page

store = DataStore()


@ui.page('/')
def index():
    ui.query('body').classes('bg-zinc-900')
    ui.query('.nicegui-content').classes('p-0 gap-0')
    ui.query('.q-page').style('padding: 0 !important') if hasattr(ui, 'query') else None
    create_main_page(store)


if __name__ in {'__main__', '__mp_main__'}:
    parser = argparse.ArgumentParser(description='Respawn Timer')
    parser.add_argument('--desktop', action='store_true', help='Run as native desktop window')
    args = parser.parse_args()
    ui.run(native=args.desktop, title='Respawn Timer', port=3000, reload=False, show=False)
