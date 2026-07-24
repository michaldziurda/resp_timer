import argparse

from nicegui import ui

from portable_store import PortableStore
from ui.portable_page import create_portable_page

store = PortableStore()


@ui.page('/')
def index():
    ui.query('body').classes('bg-zinc-900')
    ui.query('.nicegui-content').classes('p-0 gap-0')
    create_portable_page(store)


if __name__ in {'__main__', '__mp_main__'}:
    parser = argparse.ArgumentParser(description='Respawn Timer (Portable)')
    parser.add_argument('--desktop', action='store_true', help='Run as native desktop window')
    args = parser.parse_args()
    ui.run(native=args.desktop, title='Respawn Timer', port=3001, reload=False, show=False)
