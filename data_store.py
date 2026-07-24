import sqlite3
from datetime import datetime
from pathlib import Path


def format_seconds(total_seconds: float) -> str:
    secs = int(total_seconds)
    hours, remainder = divmod(secs, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours > 0:
        return f'{hours:02d}:{minutes:02d}:{seconds:02d}'
    return f'{minutes:02d}:{seconds:02d}'


def parse_time_input(text: str) -> float | None:
    text = text.strip()
    if not text:
        return None
    parts = text.split(':')
    try:
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    except ValueError:
        pass
    return None


DB_PATH = Path(__file__).parent / 'resp_timer.db'

_SCHEMA = '''
CREATE TABLE IF NOT EXISTS servers (
    name TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS locations (
    name TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS spawns (
    name TEXT PRIMARY KEY,
    resp_time REAL,
    category TEXT NOT NULL DEFAULT 'Other'
);
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spawn_name TEXT NOT NULL,
    server TEXT NOT NULL,
    location TEXT NOT NULL,
    interval_seconds REAL NOT NULL,
    recorded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alert_settings (
    key TEXT PRIMARY KEY,
    value REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS spawn_locations (
    spawn_name TEXT NOT NULL,
    server TEXT NOT NULL,
    location TEXT NOT NULL,
    PRIMARY KEY (spawn_name, server, location)
);
CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    server TEXT NOT NULL,
    location TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'Main',
    spawn_name TEXT,
    color TEXT NOT NULL DEFAULT '#27272a',
    expected_override REAL,
    use_predefined INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
);
'''


class DataStore:
    def __init__(self, db_path: str | Path = DB_PATH):
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._migrate()
        self._seed_defaults()
        self._load_alert_settings()

    def _migrate(self):
        cols = [r[1] for r in self._conn.execute('PRAGMA table_info(spawns)')]
        if 'category' not in cols:
            self._conn.execute("ALTER TABLE spawns ADD COLUMN category TEXT NOT NULL DEFAULT 'Other'")
            self._conn.commit()
        sl_cols = [r[1] for r in self._conn.execute('PRAGMA table_info(spawn_locations)')]
        if 'server' not in sl_cols:
            self._conn.execute('DROP TABLE IF EXISTS spawn_locations')
            self._conn.execute('''CREATE TABLE spawn_locations (
                spawn_name TEXT NOT NULL, server TEXT NOT NULL, location TEXT NOT NULL,
                PRIMARY KEY (spawn_name, server, location))''')
            self._conn.commit()

    def _seed_defaults(self):
        import yaml
        defaults_path = Path(__file__).parent / 'defaults.yaml'
        if not defaults_path.exists():
            return
        with open(defaults_path, encoding='utf-8') as f:
            data = yaml.safe_load(f)
        if not data:
            return

        for srv in data.get('servers', []):
            self._conn.execute('INSERT OR IGNORE INTO servers (name) VALUES (?)', (srv,))

        for loc in data.get('locations', []):
            self._conn.execute('INSERT OR IGNORE INTO locations (name) VALUES (?)', (loc,))

        for sp in data.get('spawns', []):
            self._conn.execute(
                'INSERT OR IGNORE INTO spawns (name, category) VALUES (?, ?)',
                (sp['name'], sp.get('category', 'Other')),
            )
            if sp.get('resp_time'):
                self._conn.execute(
                    'UPDATE spawns SET resp_time = ? WHERE name = ? AND resp_time IS NULL',
                    (sp['resp_time'], sp['name']),
                )

        for srv, locations in data.get('spawn_locations', {}).items():
            for loc, spawn_names in locations.items():
                for sp_name in spawn_names:
                    self._conn.execute(
                        'INSERT OR IGNORE INTO spawn_locations (spawn_name, server, location) VALUES (?, ?, ?)',
                        (sp_name, srv, loc),
                    )

        self._conn.commit()

    def _load_alert_settings(self):
        rows = {r['key']: r['value'] for r in self._conn.execute('SELECT key, value FROM alert_settings')}
        self.alert_enabled = bool(rows.get('enabled', 1))
        self.alert_threshold_long = rows.get('threshold_long', 120.0)
        self.alert_threshold_short = rows.get('threshold_short', 15.0)
        self.alert_threshold_boundary = rows.get('threshold_boundary', 300.0)

    def save_alert_settings(self):
        data = [
            ('enabled', float(self.alert_enabled)),
            ('threshold_long', self.alert_threshold_long),
            ('threshold_short', self.alert_threshold_short),
            ('threshold_boundary', self.alert_threshold_boundary),
        ]
        self._conn.executemany(
            'INSERT OR REPLACE INTO alert_settings (key, value) VALUES (?, ?)', data,
        )
        self._conn.commit()

    # --- Servers ---
    def get_servers(self) -> list[str]:
        return [r['name'] for r in self._conn.execute('SELECT name FROM servers ORDER BY rowid')]

    def add_server(self, name: str) -> None:
        if name:
            self._conn.execute('INSERT OR IGNORE INTO servers (name) VALUES (?)', (name,))
            self._conn.commit()

    def remove_server(self, name: str) -> None:
        self._conn.execute('DELETE FROM servers WHERE name = ?', (name,))
        self._conn.commit()

    # --- Locations ---
    def get_locations(self) -> list[str]:
        return [r['name'] for r in self._conn.execute('SELECT name FROM locations ORDER BY rowid')]

    def add_location(self, name: str) -> None:
        if name:
            self._conn.execute('INSERT OR IGNORE INTO locations (name) VALUES (?)', (name,))
            self._conn.commit()

    def remove_location(self, name: str) -> None:
        self._conn.execute('DELETE FROM locations WHERE name = ?', (name,))
        self._conn.execute('DELETE FROM spawn_locations WHERE location = ?', (name,))
        self._conn.commit()

    # --- Spawn-Location mapping ---
    def link_spawn_to_location(self, spawn_name: str, server: str, location: str) -> None:
        self._conn.execute(
            'INSERT OR IGNORE INTO spawn_locations (spawn_name, server, location) VALUES (?, ?, ?)',
            (spawn_name, server, location),
        )
        self._conn.commit()

    def unlink_spawn_from_location(self, spawn_name: str, server: str, location: str) -> None:
        self._conn.execute(
            'DELETE FROM spawn_locations WHERE spawn_name = ? AND server = ? AND location = ?',
            (spawn_name, server, location),
        )
        self._conn.commit()

    def get_spawns_for_location(self, server: str, location: str) -> list[str]:
        return [r['spawn_name'] for r in self._conn.execute(
            'SELECT spawn_name FROM spawn_locations WHERE server = ? AND location = ? '
            'ORDER BY spawn_name', (server, location))]

    # --- Spawns ---
    def get_spawns(self) -> list[str]:
        return [r['name'] for r in self._conn.execute('SELECT name FROM spawns ORDER BY rowid')]

    def add_spawn(self, name: str, category: str = 'Other') -> None:
        if name:
            self._conn.execute(
                'INSERT OR IGNORE INTO spawns (name, resp_time, category) VALUES (?, NULL, ?)',
                (name, category),
            )
            self._conn.commit()

    def get_spawn_category(self, name: str) -> str:
        row = self._conn.execute('SELECT category FROM spawns WHERE name = ?', (name,)).fetchone()
        return row['category'] if row else 'Other'

    def set_spawn_category(self, name: str, category: str) -> None:
        self._conn.execute('UPDATE spawns SET category = ? WHERE name = ?', (category, name))
        self._conn.commit()

    def get_spawns_by_category(self, category: str | None = None) -> list[str]:
        if category:
            return [r['name'] for r in self._conn.execute(
                'SELECT name FROM spawns WHERE category = ? ORDER BY rowid', (category,))]
        return self.get_spawns()

    def get_categories(self) -> list[str]:
        cats = [r['category'] for r in self._conn.execute(
            'SELECT DISTINCT category FROM spawns ORDER BY category')]
        if 'Other' not in cats:
            cats.append('Other')
        return cats

    def remove_spawn(self, name: str) -> None:
        self._conn.execute('DELETE FROM spawns WHERE name = ?', (name,))
        self._conn.execute('DELETE FROM spawn_locations WHERE spawn_name = ?', (name,))
        self._conn.commit()

    def get_spawn_time(self, name: str) -> float | None:
        row = self._conn.execute('SELECT resp_time FROM spawns WHERE name = ?', (name,)).fetchone()
        return row['resp_time'] if row else None

    def set_spawn_time(self, name: str, seconds: float | None) -> None:
        self._conn.execute('UPDATE spawns SET resp_time = ? WHERE name = ?', (seconds, name))
        self._conn.commit()

    # --- Records ---
    def add_record(self, spawn_name: str, server: str, location: str, interval_seconds: float) -> dict:
        recorded_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cur = self._conn.execute(
            'INSERT INTO records (spawn_name, server, location, interval_seconds, recorded_at) '
            'VALUES (?, ?, ?, ?, ?)',
            (spawn_name, server, location, interval_seconds, recorded_at),
        )
        self._conn.commit()
        return {
            'id': cur.lastrowid,
            'spawn_name': spawn_name,
            'server': server,
            'location': location,
            'interval_seconds': interval_seconds,
            'recorded_at': recorded_at,
        }

    def get_all_records(self) -> list[dict]:
        return [dict(r) for r in self._conn.execute('SELECT * FROM records ORDER BY id DESC')]

    def get_records_for(self, spawn_name: str, server: str, location: str) -> list[dict]:
        return [dict(r) for r in self._conn.execute(
            'SELECT * FROM records WHERE spawn_name = ? AND server = ? AND location = ?',
            (spawn_name, server, location),
        )]

    def get_average(self, spawn_name: str, server: str, location: str) -> float | None:
        row = self._conn.execute(
            'SELECT AVG(interval_seconds) as avg_val FROM records '
            'WHERE spawn_name = ? AND server = ? AND location = ?',
            (spawn_name, server, location),
        ).fetchone()
        return row['avg_val'] if row and row['avg_val'] is not None else None

    def delete_record(self, record_id: int) -> bool:
        cur = self._conn.execute('DELETE FROM records WHERE id = ?', (record_id,))
        self._conn.commit()
        return cur.rowcount > 0

    # --- Cards (persistent layout) ---
    def save_card(self, server: str, location: str, channel: str, spawn_name: str | None,
                  color: str, expected_override: float | None, use_predefined: bool,
                  sort_order: int) -> int:
        cur = self._conn.execute(
            'INSERT INTO cards (server, location, channel, spawn_name, color, '
            'expected_override, use_predefined, sort_order) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (server, location, channel, spawn_name, color,
             expected_override, int(use_predefined), sort_order),
        )
        self._conn.commit()
        return cur.lastrowid

    def update_card(self, card_id: int, **fields) -> None:
        if not fields:
            return
        col_map = {
            'channel': 'channel', 'spawn_name': 'spawn_name', 'color': 'color',
            'expected_override': 'expected_override', 'use_predefined': 'use_predefined',
            'sort_order': 'sort_order',
        }
        sets = []
        vals = []
        for k, v in fields.items():
            if k in col_map:
                sets.append(f'{col_map[k]} = ?')
                vals.append(int(v) if k == 'use_predefined' else v)
        if sets:
            vals.append(card_id)
            self._conn.execute(f'UPDATE cards SET {", ".join(sets)} WHERE id = ?', vals)
            self._conn.commit()

    def delete_card(self, card_id: int) -> None:
        self._conn.execute('DELETE FROM cards WHERE id = ?', (card_id,))
        self._conn.commit()

    def get_cards_for(self, server: str, location: str) -> list[dict]:
        return [dict(r) for r in self._conn.execute(
            'SELECT * FROM cards WHERE server = ? AND location = ? ORDER BY sort_order',
            (server, location),
        )]

    def get_channels_for(self, server: str, location: str) -> list[str]:
        rows = self._conn.execute(
            'SELECT channel, MIN(sort_order) as min_order FROM cards '
            'WHERE server = ? AND location = ? GROUP BY channel ORDER BY min_order',
            (server, location),
        ).fetchall()
        return [r['channel'] for r in rows] if rows else []

    # --- Generic table helpers (whitelisted to safe tables) ---

    _EDITABLE_TABLES = {
        ('servers', 'name'),
        ('locations', 'name'),
    }

    def get_table_rows(self, table_name: str, col: str) -> list[dict]:
        if (table_name, col) not in self._EDITABLE_TABLES:
            raise ValueError(f'Table/column not allowed: {table_name}.{col}')
        return [dict(r) for r in self._conn.execute(
            f'SELECT rowid, {col} FROM {table_name} ORDER BY rowid')]

    def rename_entry(self, table_name: str, col: str, old_val: str, new_val: str) -> None:
        if (table_name, col) not in self._EDITABLE_TABLES:
            raise ValueError(f'Table/column not allowed: {table_name}.{col}')
        self._conn.execute(
            f'UPDATE {table_name} SET {col} = ? WHERE {col} = ?', (new_val, old_val))
        self._conn.commit()

    # --- Spawn-location details ---

    def get_spawn_location_details(self) -> list[dict]:
        return [dict(r) for r in self._conn.execute('''
            SELECT sl.spawn_name, sl.server, sl.location, s.category, s.resp_time
            FROM spawn_locations sl
            JOIN spawns s ON s.name = sl.spawn_name
            ORDER BY sl.server, sl.location, s.category, sl.spawn_name
        ''')]

    def spawn_exists(self, name: str) -> bool:
        return self._conn.execute(
            'SELECT 1 FROM spawns WHERE name = ?', (name,)).fetchone() is not None

    def update_spawn_location(self, old_spawn: str, old_server: str, old_location: str,
                              new_spawn: str, new_server: str, new_location: str) -> None:
        self._conn.execute(
            'UPDATE spawn_locations SET spawn_name=?, server=?, location=? '
            'WHERE spawn_name=? AND server=? AND location=?',
            (new_spawn, new_server, new_location, old_spawn, old_server, old_location))
        self._conn.commit()

    def rename_spawn(self, old_name: str, new_name: str) -> None:
        self._conn.execute('UPDATE records SET spawn_name=? WHERE spawn_name=?',
                           (new_name, old_name))
        self._conn.execute('UPDATE cards SET spawn_name=? WHERE spawn_name=?',
                           (new_name, old_name))
        self._conn.commit()
