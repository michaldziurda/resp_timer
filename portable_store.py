import json
from pathlib import Path

STATE_PATH = Path(__file__).parent / 'portable_state.json'

_DEFAULTS = {
    'groups': ['Main'],
    'cards': [],
    'alert_settings': {
        'enabled': True,
        'threshold_long': 120.0,
        'threshold_short': 15.0,
        'threshold_boundary': 300.0,
    },
    'next_id': 1,
}


class PortableStore:
    def __init__(self, path: str | Path = STATE_PATH):
        self._path = Path(path)
        self._data = self._load()
        self._load_alert_settings()

    def _load(self) -> dict:
        if self._path.exists():
            with open(self._path, encoding='utf-8') as f:
                data = json.load(f)
            for key, default in _DEFAULTS.items():
                data.setdefault(key, default if not isinstance(default, (list, dict)) else type(default)(default))
            return data
        return json.loads(json.dumps(_DEFAULTS))

    def _save(self):
        with open(self._path, 'w', encoding='utf-8') as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def _load_alert_settings(self):
        s = self._data['alert_settings']
        self.alert_enabled = s.get('enabled', True)
        self.alert_threshold_long = s.get('threshold_long', 120.0)
        self.alert_threshold_short = s.get('threshold_short', 15.0)
        self.alert_threshold_boundary = s.get('threshold_boundary', 300.0)

    def save_alert_settings(self):
        self._data['alert_settings'] = {
            'enabled': self.alert_enabled,
            'threshold_long': self.alert_threshold_long,
            'threshold_short': self.alert_threshold_short,
            'threshold_boundary': self.alert_threshold_boundary,
        }
        self._save()

    # --- Groups ---

    def get_groups(self) -> list[str]:
        return list(self._data['groups'])

    def save_groups(self, groups: list[str]):
        self._data['groups'] = list(groups)
        self._save()

    # --- Cards ---

    def save_card(self, channel: str, spawn_name: str | None, color: str,
                  last_time: float | None, sort_order: int) -> int:
        card_id = self._data['next_id']
        self._data['next_id'] = card_id + 1
        self._data['cards'].append({
            'id': card_id,
            'channel': channel,
            'spawn_name': spawn_name,
            'color': color,
            'last_time': last_time,
            'sort_order': sort_order,
        })
        self._save()
        return card_id

    def update_card(self, card_id: int, **fields) -> None:
        for card in self._data['cards']:
            if card['id'] == card_id:
                for k, v in fields.items():
                    if k in ('channel', 'spawn_name', 'color', 'last_time', 'sort_order'):
                        card[k] = v
                self._save()
                return

    def delete_card(self, card_id: int) -> None:
        self._data['cards'] = [c for c in self._data['cards'] if c['id'] != card_id]
        self._save()

    def get_all_cards(self) -> list[dict]:
        return sorted(self._data['cards'], key=lambda c: c.get('sort_order', 0))
