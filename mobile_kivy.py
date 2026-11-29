"""Native mobile Kivy UI for Android packaging (shares the offline SQLite + triage core).

Run locally (after `pip install kivy plyer`) or package to Android APK with `buildozer`.
"""

from __future__ import annotations

import webbrowser
from urllib.parse import quote

from odisha_emergency.db import DEFAULT_DB_PATH, find_nearest_hospitals, init_db, list_locations
from odisha_emergency.triage import evaluate_emergency, list_rules

try:
    from kivy.app import App
    from kivy.metrics import dp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.spinner import Spinner
    from kivy.uix.textinput import TextInput
except ImportError as exc:  # pragma: no cover - optional mobile dependency
    raise SystemExit(
        "Kivy is not installed in this Python environment. "
        "Run `python3 mobile_web.py` for the zero-dependency mobile PWA, "
        "or build the Android APK via buildozer (see README.md)."
    ) from exc


class OdishaEmergencyKivyApp(App):
    """Offline-first Kivy mobile interface for acute emergencies in Odisha."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.db_path = init_db(DEFAULT_DB_PATH)
        self.locations = list_locations(db_path=self.db_path)
        self.lat = 20.2669
        self.lon = 85.8436
        self.selected_code = "road_accident"

    def build(self):
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))

        root.add_widget(
            Label(
                text="ODISHA OFFLINE EMERGENCY FINDER",
                size_hint_y=None,
                height=dp(32),
                bold=True,
                halign="center",
            )
        )

        sos_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(44), spacing=dp(8))
        btn_108 = Button(text="Call 108 (Ambulance)", background_color=(0.85, 0.15, 0.15, 1))
        btn_108.bind(on_release=lambda *_: webbrowser.open("tel:108"))
        btn_112 = Button(text="Call 112 (Emergency)", background_color=(0.75, 0.12, 0.12, 1))
        btn_112.bind(on_release=lambda *_: webbrowser.open("tel:112"))
        sos_row.add_widget(btn_108)
        sos_row.add_widget(btn_112)
        root.add_widget(sos_row)

        loc_names = [f"{loc.name} ({loc.district})" for loc in self.locations]
        self.loc_spinner = Spinner(
            text=loc_names[0] if loc_names else "Bhubaneswar",
            values=loc_names,
            size_hint_y=None,
            height=dp(44),
        )
        self.loc_spinner.bind(text=self._on_location_selected)
        root.add_widget(self.loc_spinner)

        gps_btn = Button(text="Use Device GPS (Offline)", size_hint_y=None, height=dp(44))
        gps_btn.bind(on_release=self._try_gps)
        root.add_widget(gps_btn)

        rules = list_rules()
        rule_labels = [f"{r.code}: {r.short_label}" for r in rules]
        self.rule_spinner = Spinner(
            text=rule_labels[0],
            values=rule_labels,
            size_hint_y=None,
            height=dp(44),
        )
        self.rule_spinner.bind(text=self._on_rule_selected)
        root.add_widget(self.rule_spinner)

        self.symptom_input = TextInput(
            hint_text="Optional symptom (e.g. asthma, snakebite, bleeding)",
            multiline=False,
            size_hint_y=None,
            height=dp(44),
        )
        root.add_widget(self.symptom_input)

        find_btn = Button(
            text="Find Nearest Emergency Hospitals",
            size_hint_y=None,
            height=dp(48),
            background_color=(0.85, 0.18, 0.18, 1),
        )
        find_btn.bind(on_release=lambda *_: self._refresh_results())
        root.add_widget(find_btn)

        self.results_box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(8),
            padding=(0, dp(4)),
        )
        self.results_box.bind(minimum_height=self.results_box.setter("height"))

        scroll = ScrollView()
        scroll.add_widget(self.results_box)
        root.add_widget(scroll)

        self._refresh_results()
        return root

    def _on_location_selected(self, _spinner, text: str) -> None:
        for loc in self.locations:
            if f"{loc.name} ({loc.district})" == text:
                self.lat, self.lon = loc.lat, loc.lon
                self._refresh_results()
                break

    def _on_rule_selected(self, _spinner, text: str) -> None:
        self.selected_code = text.split(":", 1)[0].strip()
        self.symptom_input.text = ""
        self._refresh_results()

    def _try_gps(self, _btn) -> None:
        try:
            from plyer import gps

            def on_location(**kwargs):
                self.lat = float(kwargs.get("lat", self.lat))
                self.lon = float(kwargs.get("lon", self.lon))
                gps.stop()
                self._refresh_results()

            gps.configure(on_location=on_location)
            gps.start(minTime=1000, minDistance=1)
        except Exception:
            self._add_wrapped_label("Hardware GPS unavailable here; keep using Odisha town selector.")

    def _add_wrapped_label(self, text: str, bold: bool = False) -> None:
        lbl = Label(
            text=text,
            size_hint_y=None,
            halign="left",
            valign="top",
            bold=bold,
        )
        lbl.bind(
            width=lambda inst, val: setattr(inst, "text_size", (max(val - dp(8), dp(100)), None)),
            texture_size=lambda inst, val: setattr(inst, "height", val[1] + dp(8)),
        )
        self.results_box.add_widget(lbl)

    def _refresh_results(self) -> None:
        self.results_box.clear_widgets()
        query = self.symptom_input.text.strip() or None
        decision = evaluate_emergency(code=None if query else self.selected_code, query=query)
        if not decision.is_acute:
            self._add_wrapped_label(decision.message, bold=True)
            return

        matches = find_nearest_hospitals(
            lat=self.lat,
            lon=self.lon,
            rule=decision.matched_rule,
            limit=6,
            db_path=self.db_path,
        )
        self._add_wrapped_label(decision.message, bold=True)
        if decision.matched_rule:
            steps = "\n".join(f"- {s}" for s in decision.matched_rule.first_aid_steps)
            self._add_wrapped_label(f"Immediate Steps:\n{steps}")

        for idx, match in enumerate(matches, start=1):
            h = match.hospital
            status = "EXACT MATCH" if match.is_exact_match else "24/7 ER FALLBACK"
            self._add_wrapped_label(
                f"{idx}. {h.name} ({match.distance_km:.1f} km) [{status}]\n"
                f"{h.address}\n"
                f"Emergency: {h.emergency_phone} | Ambulance: {h.ambulance_phone}"
            )
            actions = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(40), spacing=dp(6))
            call_btn = Button(text=f"Call {h.emergency_phone}", background_color=(0.1, 0.6, 0.25, 1))
            call_btn.bind(on_release=lambda _b, phone=h.emergency_phone: webbrowser.open(f"tel:{phone}"))
            map_url = f"geo:{h.lat},{h.lon}?q={h.lat},{h.lon}({quote(h.name)})"
            map_btn = Button(text="Offline Map", background_color=(0.2, 0.3, 0.45, 1))
            map_btn.bind(on_release=lambda _b, url=map_url: webbrowser.open(url))
            actions.add_widget(call_btn)
            actions.add_widget(map_btn)
            self.results_box.add_widget(actions)


if __name__ == "__main__":
    OdishaEmergencyKivyApp().run()
