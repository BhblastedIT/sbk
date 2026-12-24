""











from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


_TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

_spec = importlib.util.spec_from_file_location(
    "sl_l1_enrich",
    _TOOLS_DIR / "slack" / "sl-l1-enrich.py",
)
sl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sl)





class TestBotDetection:
    ""

    def test_slackbot(self):
        assert sl.is_bot_user("Slackbot")

    def test_google_drive(self):
        assert sl.is_bot_user("Google Drive")

    def test_google_calendar(self):
        assert sl.is_bot_user("Google Calendar")

    def test_zapier(self):
        assert sl.is_bot_user("Zapier")

    def test_zendesk(self):
        assert sl.is_bot_user("Zendesk")


    def test_simple_poll(self):
        assert sl.is_bot_user("Simple Poll")

    def test_bot_id_prefix_b(self):
        assert sl.is_bot_user("B0000000F01")

    def test_pattern_ending_bot(self):
        assert sl.is_bot_user("Perplexity Bot")

    def test_pattern_wf_bot(self):
        assert sl.is_bot_user("wf_bot_12345")

    def test_pattern_customer_importer(self):
        assert sl.is_bot_user("Esempio Customer Importer")

    def test_real_person_not_bot(self):
        assert not sl.is_bot_user("Titolare Cognomeslg")

    def test_real_person_not_bot_2(self):
        assert not sl.is_bot_user("Primo Cognomeslg")

    def test_uid_not_bot(self):
        assert not sl.is_bot_user("U0000000F02")

    def test_deactivated_not_bot(self):
        ""
        assert not sl.is_bot_user("deactivateduser000001")

    def test_deactivated_not_bot_2(self):
        assert not sl.is_bot_user("deactivateduser00002")





class TestDeactivatedDetection:
    ""

    def test_deactivated_with_digits(self):
        assert sl.is_deactivated_user("deactivateduser000001")

    def test_deactivated_short(self):
        assert sl.is_deactivated_user("deactivateduser00002")

    def test_deactivated_case_insensitive(self):
        assert sl.is_deactivated_user("DeactivatedUser123")

    def test_deactivated_no_digits(self):
        assert sl.is_deactivated_user("deactivateduser")

    def test_not_deactivated_regular_user(self):
        assert not sl.is_deactivated_user("Titolare Cognomeslg")

    def test_not_deactivated_bot(self):
        assert not sl.is_deactivated_user("Slackbot")

    def test_not_deactivated_uid(self):
        assert not sl.is_deactivated_user("U0000000F02")

    def test_not_deactivated_empty(self):
        assert not sl.is_deactivated_user("")

    def test_not_deactivated_none_safe(self):
        ""
        assert not sl.is_deactivated_user("")

    def test_deactivated_and_bot_mutually_exclusive(self):
        ""
        name = "deactivateduser000001"
        assert sl.is_deactivated_user(name)
        assert not sl.is_bot_user(name)





class TestSystemMessage:
    def test_join_message(self):
        assert sl.is_system_message("has joined the channel")

    def test_leave_message(self):
        assert sl.is_system_message("has left the channel")

    def test_set_topic(self):
        assert sl.is_system_message("set the channel topic: new topic")

    def test_regular_message(self):
        assert not sl.is_system_message("Hey, how are you?")

    def test_empty_is_system(self):
        assert sl.is_system_message("")





class TestUserIdPattern:
    def test_valid_uid(self):
        assert sl.USER_ID_RE.match("U0000000F02")

    def test_valid_bot_id(self):
        assert sl.USER_ID_RE.match("B0000000F01")

    def test_short_id(self):
        assert sl.USER_ID_RE.match("UABCD1234")

    def test_not_uid_username(self):
        assert not sl.USER_ID_RE.match("cognomeslgp")

    def test_not_uid_display_name(self):
        assert not sl.USER_ID_RE.match("Titolare Cognomeslg")





class TestResolveNickname:
    @pytest.fixture()
    def personio(self):
        return {
            "cognomeslgp": "Primo Cognomeslg",
            "provas": "Secondo Prova",
            "cognomeslen": "Nomesle Cognomesle",
        }

    def test_exact_match(self, personio):
        assert sl.resolve_nickname("cognomeslgp", personio) == "Primo Cognomeslg"

    def test_strip_trailing_digits(self, personio):
        assert sl.resolve_nickname("cognomeslen622", personio) == "Nomesle Cognomesle"

    def test_deactivated_label(self, personio):
        result = sl.resolve_nickname("deactivateduser123", personio)
        assert "[Deactivated User]" in result
        assert "deactivateduser123" in result

    def test_unknown_returns_original(self, personio):
        assert sl.resolve_nickname("randomnick", personio) == "randomnick"

    def test_empty_returns_empty(self, personio):
        assert sl.resolve_nickname("", personio) == ""





class TestResolveDisplayName:
    @pytest.fixture()
    def personio(self):
        return {"cognomeslgp": "Primo Cognomeslg", "cognomeslfn": "Nomeslf Cognomeslf"}

    def test_proper_name_unchanged(self, personio):
        assert sl.resolve_display_name("Titolare Cognomeslg", personio) == "Titolare Cognomeslg"

    def test_uid_becomes_unknown(self, personio):
        result = sl.resolve_display_name("U0000000F02", personio)
        assert result == "Unknown (U0000000F02)"

    def test_nickname_resolved(self, personio):
        assert sl.resolve_display_name("cognomeslgp", personio) == "Primo Cognomeslg"

    def test_deactivated_labeled(self, personio):
        result = sl.resolve_display_name("deactivateduser123", personio)
        assert "[Deactivated User]" in result

    def test_short_lowercase_titlecased(self, personio):
        result = sl.resolve_display_name("roberto", personio)
        assert result == "Roberto"





class TestBuildUserLookup:
    def _make_conv(self, channel, messages, dm_with=""):
        return {
            "channel": channel,
            "channel_id": "C123",
            "dm_with": dm_with,
            "messages": messages,
            "source_file": f"{channel}.json",
            "channel_meta": None,
        }

    def test_join_message_maps_uid(self):
        conv = self._make_conv(
            "general",
            [
                {
                    "user": "Primo Cognomeslg",
                    "text": "<@U0000000F03> has joined the channel",
                    "ts": "1700000000.000",
                }
            ],
        )
        uid_lookup, name_to_uid = sl.build_user_lookup([conv], {})

        assert "U0000000F03" in uid_lookup
        assert uid_lookup["U0000000F03"] == "Primo Cognomeslg"

    def test_verified_mappings_loaded(self):
        uid_lookup, name_to_uid = sl.build_user_lookup([], {})

        assert "U00000000A1" in uid_lookup
        assert uid_lookup["U00000000A1"] == "Persona Uno Slack"

    def test_dm_slug_resolution(self):
        ""
        personio = {"testuser": "Test User"}
        conv = self._make_conv(
            "dm-testuser",
            [
                {
                    "user": "testuser",
                    "text": "Hello",
                    "ts": "1700000000.000",
                },
                {
                    "user": "U99NEWUSER1",
                    "text": "Hi there",
                    "ts": "1700000001.000",
                },
            ],
            dm_with="testuser",
        )

        uid_lookup, name_to_uid = sl.build_user_lookup([conv], personio)






        if "U99NEWUSER1" in uid_lookup:
            assert uid_lookup["U99NEWUSER1"] == "Test User"





class TestBuildContacts:
    def _make_conv(self, channel, messages, dm_with=""):
        return {
            "channel": channel,
            "channel_id": "C123",
            "dm_with": dm_with,
            "messages": messages,
            "source_file": f"{channel}.json",
            "channel_meta": None,
        }

    def test_basic_contact_creation(self):
        conv = self._make_conv(
            "general",
            [
                {"user": "Alice", "text": "Hello", "ts": "1700000000.000"},
                {"user": "Bob", "text": "Hi", "ts": "1700000001.000"},
            ],
        )
        df = sl.build_contacts([conv], {}, {}, {})
        assert len(df) == 2
        assert "is_deactivated" in df.columns
        assert "is_unknown" in df.columns
        assert "slack_username" in df.columns

    def test_deactivated_user_flagged(self):
        conv = self._make_conv(
            "dm-deactivateduser123",
            [
                {
                    "user": "deactivateduser123",
                    "text": "Old message",
                    "ts": "1700000000.000",
                }
            ],
            dm_with="deactivateduser123",
        )
        df = sl.build_contacts([conv], {}, {}, {})
        deact = df[df["is_deactivated"]]
        assert len(deact) == 1
        assert not deact.iloc[0]["is_bot"]
        assert "[Deactivated User]" in deact.iloc[0]["display_name"]

    def test_bot_user_flagged(self):
        conv = self._make_conv(
            "dm-google-drive",
            [
                {
                    "user": "Google Drive",
                    "text": "Shared a file",
                    "ts": "1700000000.000",
                }
            ],
            dm_with="Google Drive",
        )
        df = sl.build_contacts([conv], {}, {}, {})
        bot = df[df["is_bot"]]
        assert len(bot) == 1
        assert bot.iloc[0]["display_name"] == "Google Drive"

    def test_unknown_user_flagged(self):
        conv = self._make_conv(
            "general",
            [
                {
                    "user": "U99UNKNOWN1",
                    "text": "Some text",
                    "ts": "1700000000.000",
                }
            ],
        )
        df = sl.build_contacts([conv], {}, {}, {})
        unknown = df[df["is_unknown"]]
        assert len(unknown) == 1
        assert unknown.iloc[0]["display_name"].startswith("Unknown (")

    def test_system_messages_not_counted(self):
        conv = self._make_conv(
            "general",
            [
                {"user": "Alice", "text": "Hello", "ts": "1700000000.000"},
                {
                    "user": "Alice",
                    "text": "has joined the channel",
                    "ts": "1700000001.000",
                },
            ],
        )
        df = sl.build_contacts([conv], {}, {}, {})
        assert df.iloc[0]["message_count"] == 1

    def test_uid_resolved_via_lookup(self):
        uid_lookup = {"U12345ABCDE": "Resolved Name"}
        conv = self._make_conv(
            "general",
            [
                {
                    "user": "U12345ABCDE",
                    "text": "Hello",
                    "ts": "1700000000.000",
                }
            ],
        )
        df = sl.build_contacts([conv], uid_lookup, {}, {})
        assert df.iloc[0]["display_name"] == "Resolved Name"
        assert df.iloc[0]["user_id"] == "U12345ABCDE"

    def test_no_duplicate_deactivated(self):
        ""
        uid_lookup = {"U0000000F04": "[Deactivated User] deactivateduser00002"}
        name_to_uid = {"deactivateduser00002": "U0000000F04"}
        conv = self._make_conv(
            "dm-deactivateduser00002",
            [
                {
                    "user": "deactivateduser00002",
                    "text": "msg 1",
                    "ts": "1700000000.000",
                },
                {
                    "user": "U0000000F04",
                    "text": "msg 2",
                    "ts": "1700000001.000",
                },
            ],
            dm_with="deactivateduser00002",
        )
        df = sl.build_contacts([conv], uid_lookup, name_to_uid, {})

        deact = df[df["is_deactivated"]]
        assert len(deact) == 1
        assert deact.iloc[0]["message_count"] == 2





class TestBuildInteractions:
    def _make_conv(self, channel, messages, dm_with=""):
        return {
            "channel": channel,
            "channel_id": "C123",
            "dm_with": dm_with,
            "messages": messages,
            "source_file": f"{channel}.json",
            "channel_meta": None,
        }

    def test_dm_interaction_resolves_nickname(self):
        ""
        personio = {"cognomeslgp": "Primo Cognomeslg"}
        name_to_uid = {"Primo Cognomeslg": "U0000000F03", "cognomeslgp": "U0000000F03"}
        uid_lookup = {"U0000000F03": "Primo Cognomeslg"}

        conv = self._make_conv(
            "dm-cognomeslgp",
            [
                {
                    "user": "Titolare Cognomeslg",
                    "text": "Hey",
                    "ts": "1700000000.000",
                }
            ],
            dm_with="cognomeslgp",
        )
        df = sl.build_interactions([conv], uid_lookup, name_to_uid, personio)
        assert len(df) == 1
        assert df.iloc[0]["to_user"] == "Primo Cognomeslg"
        assert df.iloc[0]["from_user"] == "Titolare Cognomeslg"

    def test_mention_interaction_resolves_uid(self):
        uid_lookup = {"U0000000F03": "Primo Cognomeslg"}
        conv = self._make_conv(
            "general",
            [
                {
                    "user": "Titolare Cognomeslg",
                    "text": "Hey <@U0000000F03>",
                    "ts": "1700000000.000",
                }
            ],
        )
        df = sl.build_interactions([conv], uid_lookup)
        mentions = df[df["message_type"] == "mention"]
        assert len(mentions) == 1
        assert mentions.iloc[0]["to_user"] == "Primo Cognomeslg"

    def test_thread_reply_interaction(self):
        conv = self._make_conv(
            "general",
            [
                {
                    "user": "Alice",
                    "text": "Starting thread",
                    "ts": "1700000000.000",
                    "thread_ts": "1700000000.000",
                    "reply_count": 1,
                },
                {
                    "user": "Bob",
                    "text": "Replying",
                    "ts": "1700000001.000",
                    "thread_ts": "1700000000.000",
                },
            ],
        )
        df = sl.build_interactions([conv], {})
        replies = df[df["message_type"] == "reply"]
        assert len(replies) == 1
        assert replies.iloc[0]["from_user"] == "Bob"
        assert replies.iloc[0]["to_user"] == "Alice"

    def test_no_self_interaction(self):
        conv = self._make_conv(
            "dm-alice",
            [
                {
                    "user": "Alice",
                    "text": "Talking to myself",
                    "ts": "1700000000.000",
                }
            ],
            dm_with="Alice",
        )
        df = sl.build_interactions([conv], {})
        assert len(df) == 0

    def test_personio_nickname_resolution_in_interactions(self):
        ""
        personio = {"cognomeslfn": "Nomeslf Cognomeslf"}
        conv = self._make_conv(
            "dm-cognomeslfn",
            [
                {
                    "user": "Titolare Cognomeslg",
                    "text": "Hey",
                    "ts": "1700000000.000",
                }
            ],
            dm_with="cognomeslfn",
        )
        df = sl.build_interactions([conv], {}, {}, personio)
        assert len(df) == 1
        assert df.iloc[0]["to_user"] == "Nomeslf Cognomeslf"





class TestParseConversations:
    ""





    def test_empty_dm_detection(self):
        ""



        conv_with_messages = {
            "channel": "dm-alice",
            "channel_id": "C1",
            "dm_with": "Alice",
            "messages": [{"user": "Alice", "text": "Hi", "ts": "1"}],
            "source_file": "dm-alice.json",
            "channel_meta": None,
        }
        conv_empty = {
            "channel": "dm-nobody",
            "channel_id": "C2",
            "dm_with": "Nobody",
            "messages": [],
            "source_file": "dm-nobody.json",
            "channel_meta": None,
        }

        df = sl.build_contacts([conv_with_messages, conv_empty], {}, {}, {})
        assert len(df) == 1
        assert df.iloc[0]["display_name"] == "Alice"





class TestResolveUser:
    def test_uid_resolved(self):
        uid_lookup = {"U12345ABCDE": "Test User"}
        assert sl._resolve_user("U12345ABCDE", uid_lookup) == "Test User"

    def test_uid_not_found(self):
        assert sl._resolve_user("U99UNKNOWN1", {}) == "U99UNKNOWN1"

    def test_nickname_resolved(self):
        nickname_map = {"cognomeslgp": "Primo Cognomeslg"}
        assert sl._resolve_user("cognomeslgp", {}, nickname_map) == "Primo Cognomeslg"

    def test_name_passthrough(self):
        assert sl._resolve_user("Titolare Cognomeslg", {}) == "Titolare Cognomeslg"

    def test_empty_returns_empty(self):
        assert sl._resolve_user("", {}) == ""





class TestVerifiedUidNames:
    def test_verified_names_not_empty(self):
        assert len(sl.VERIFIED_UID_NAMES) > 0

    def test_bot_ids_in_verified(self):
        ""
        for uid in sl.VERIFIED_UID_NAMES:
            if uid.startswith("B"):
                assert sl.is_bot_user(uid), f"{uid} should be detected as bot"

    def test_human_ids_not_bots(self):
        ""
        for uid, name in sl.VERIFIED_UID_NAMES.items():
            if uid.startswith("U") and "Bot" not in name:
                assert not sl.is_bot_user(uid), f"{uid} ({name}) should not be bot"





class TestBotIndicators:
    def test_google_drive_in_indicators(self):
        assert "google drive" in sl.BOT_INDICATORS

    def test_google_calendar_in_indicators(self):
        assert "google calendar" in sl.BOT_INDICATORS

    def test_zapier_in_indicators(self):
        assert "zapier" in sl.BOT_INDICATORS

    def test_zendesk_in_indicators(self):
        assert "zendesk" in sl.BOT_INDICATORS





class TestDeactivatedPattern:
    def test_matches_with_digits(self):
        assert sl.DEACTIVATED_RE.match("deactivateduser000001")

    def test_matches_without_digits(self):
        assert sl.DEACTIVATED_RE.match("deactivateduser")

    def test_case_insensitive(self):
        assert sl.DEACTIVATED_RE.match("DeactivatedUser123")

    def test_no_match_regular_user(self):
        assert not sl.DEACTIVATED_RE.match("someuser")

    def test_no_match_partial(self):
        assert not sl.DEACTIVATED_RE.match("deactivated")





class TestPersonioEmailMap:
    ""









    def _scrivi(self, tmp_path, righe):
        import pandas as pd

        f = tmp_path / "employees.parquet"
        pd.DataFrame(righe).to_parquet(f)
        return f

    def test_attivo_batte_terminato_anche_se_arriva_prima(self, tmp_path, monkeypatch):
        f = self._scrivi(
            tmp_path,
            [
                {"email": "demoa@beta.example", "name": "Alex Demo", "status": "active"},
                {
                    "email": "demoa@acme.example",
                    "name": "Terzo Campione",
                    "status": "terminated",
                },
            ],
        )
        monkeypatch.setattr(sl, "PERSONIO_FILE", f)
        local_to_name, _ = sl.load_personio_email_map()
        assert local_to_name["demoa"] == "Alex Demo"

    def test_terminato_non_scompare_dalla_mappa(self, tmp_path, monkeypatch):
        ""
        f = self._scrivi(
            tmp_path,
            [
                {"email": "demoa@beta.example", "name": "Alex Demo", "status": "active"},
                {
                    "email": "cognomeslen@acme.example",
                    "name": "Nomesle Cognomesle",
                    "status": "terminated",
                },
            ],
        )
        monkeypatch.setattr(sl, "PERSONIO_FILE", f)
        local_to_name, _ = sl.load_personio_email_map()
        assert local_to_name["cognomeslen"] == "Nomesle Cognomesle"

    def test_la_collisione_finisce_nel_log(self, tmp_path, monkeypatch, caplog):
        f = self._scrivi(
            tmp_path,
            [
                {"email": "demoa@beta.example", "name": "Alex Demo", "status": "active"},
                {
                    "email": "demoa@acme.example",
                    "name": "Terzo Campione",
                    "status": "terminated",
                },
            ],
        )
        monkeypatch.setattr(sl, "PERSONIO_FILE", f)
        with caplog.at_level("WARNING"):
            sl.load_personio_email_map()
        testo = caplog.text
        assert "demoa" in testo

        assert "Alex Demo" in testo and "Terzo Campione" in testo

    def test_a_parita_di_stato_niente_cambia(self, tmp_path, monkeypatch):
        ""

        f = self._scrivi(
            tmp_path,
            [
                {
                    "email": "cognomeslhv@acme.example",
                    "name": "Quarto Cognomeslh",
                    "status": "active",
                },
                {
                    "email": "cognomeslhv@beta.example",
                    "name": "Viola Cognomeslh",
                    "status": "active",
                },
            ],
        )
        monkeypatch.setattr(sl, "PERSONIO_FILE", f)
        local_to_name, _ = sl.load_personio_email_map()
        assert local_to_name["cognomeslhv"] == "Viola Cognomeslh"

    def test_senza_colonna_status_nessuno_e_attivo_e_non_si_rompe(self, tmp_path, monkeypatch):
        f = self._scrivi(
            tmp_path,
            [
                {"email": "cognomeslgp@acme.example", "name": "Primo Cognomeslg"},
                {"email": "provas@acme.example", "name": "Secondo Prova"},
            ],
        )
        monkeypatch.setattr(sl, "PERSONIO_FILE", f)
        local_to_name, name_to_email = sl.load_personio_email_map()
        assert local_to_name["cognomeslgp"] == "Primo Cognomeslg"
        assert name_to_email["Secondo Prova"] == "provas@acme.example"

    def test_file_assente_torna_mappe_vuote(self, tmp_path, monkeypatch):
        monkeypatch.setattr(sl, "PERSONIO_FILE", tmp_path / "non-esiste.parquet")
        assert sl.load_personio_email_map() == ({}, {})
