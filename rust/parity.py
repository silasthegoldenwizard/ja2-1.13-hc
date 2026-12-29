#!/usr/bin/env python3
"""C++ und Rust im selben geprüften Enginebaum vergleichen."""

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess as sp
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from game_probe import check_exports, fixed_names_probe, host_format_probe, palette_probe, timer_probe, timer_wait_probe
from playtest.backends import SHARED_ADAPTERS, SURFACE_ETRLE, adapter_symbols, cpp_symbols, shared_symbols
from playtest.calls import declarations
from playtest.image_probe import image_probe
from playtest.ini_vfs import ini_probe
from playtest.raster_vfs import RASTER_CALLERS
from playtest.surface import surface_probe
from playtest.xml_vfs import xml_probe
from playtest.screen import screen_probe
from playtest.main_probe import main_probe
from parity_cache import (
    BASE, CACHE, ENGINE, EXPECTED, FOUNDATION_SWITCHES, ROOT, RUST, SWITCHES, checked_tree, configure, directory,
    engine_options, input_hash, locked, prepare, require, verify_config, write_atomic,
)


INPUT_EVENTS = {"ja2_input_" + op for op in ("key", "bound", "focus", "generation", "barrier", "window", "project", "logical", "confine",
                                           "button", "wheel", "is_mouse", "release", "queue", "queue_pending", "inside")}
INPUT_POINTER = {"ja2_input_action", "ja2_input_replay", "ja2_input_motion",
                 "ja2_input_region", "ja2_input_region_button", "ja2_input_help", "ja2_input_help_frame",
                 "ja2_input_pick", "ja2_input_notice", "ja2_input_cursor", "ja2_input_register", "ja2_input_mutate"}
INPUT_BUTTONS = {"ja2_input_gui_" + op for op in ("press", "sound", "anchor", "leave", "cancel", "control", "paint", "place",
                                                 "clip", "label", "line", "icon", "frame", "skin", "overlay", "tiles", "pixels",
                                                 "picture_add", "picture_drop", "picture_swap",
                                                 "sweep", "vacancy", "flow", "release", "ink", "wrap", "draw", "forced", "style", "create", "resource", "bind_icon")}


AUDIO_ENGINE = {"ja2_audio_pcm", "ja2_audio_stream", "ja2_audio_limit", "ja2_audio_allocate",
                "ja2_audio_settings", "ja2_audio_outcome", "ja2_audio_evict",
                "ja2_audio_reserve", "ja2_audio_available", "ja2_audio_append", "ja2_audio_pass",
                "ja2_audio_random", "ja2_audio_pending", "ja2_audio_throttle", "ja2_audio_position",
                "ja2_audio_cache_key", "ja2_audio_cache_change", "ja2_audio_cache_admit", "ja2_audio_cache_rule",
                "ja2_audio_control", "ja2_audio_select", "ja2_audio_history"}
AUDIO_DECODE = {"ja2_audio_decode_" + key for key in ("frame", "limit", "pcm", "step", "read")}
AUDIO_MOVIE = {"ja2_audio_movie_" + key for key in ("layout", "cadence", "time", "step")}
AUDIO_MEDIA = {"ja2_audio_media_read", "ja2_audio_media_seek"}
AUDIO_BUTTONS = {"ja2_audio_scheme", "ja2_audio_button", "ja2_audio_button_result"}
AUDIO_AMBIENT = {"ja2_audio_ambient_file", "ja2_audio_ambient_record", "ja2_audio_ambient_period"}
FILE_IO = {"ja2_file_open", "ja2_file_begin_io", "ja2_file_finish_io", "ja2_file_query", "ja2_file_query_result",
           "ja2_file_publish", "ja2_file_remove", "ja2_file_contains", "ja2_file_invalidate", "ja2_file_pop"}
FILE_PATHS = {"ja2_file_size", "ja2_file_find", "ja2_file_sound_search", "ja2_file_join", "ja2_file_date"}
SAVE_MINES = {"ja2_save_mine_records", "ja2_save_mine_records_confirm", "ja2_save_mines_write"}
SAVE_DIVISION_WRITERS = {"ja2_save_asd_write", "ja2_save_individual_militia_write", "ja2_save_militia_record_write"}
SAVE_ARCHIVE_WRITERS = {"DynamicDialogue.cpp": "ja2_save_dynamic_dialogue_write", "PMC.cpp": "ja2_save_pmc_write"}
SAVE_MAPSTATE_READERS = {"ja2_save_strategic_info_read", "ja2_save_underground_read", "ja2_save_mine_list_read",
                         "ja2_save_mines_read", "ja2_save_map_messages_read"}
SAVE_MISSION_READERS = {"ja2_save_strategic_events_read", "ja2_save_militia_record_read", "ja2_save_individual_militia_read",
                        "ja2_save_refresh_missions_read", "ja2_save_rebel_read"}
SAVE_HISTORY_READERS = {"ja2_save_campaign_stats_read", "ja2_save_incident_stats_read",
                        "ja2_save_asd_read", "ja2_save_dynamic_dialogue_read", "ja2_save_pmc_read"}
SAVE_STATS_WRITERS = {"ja2_save_campaign_stats_write", "ja2_save_incident_stats_write"}
SAVE_CAMPAIGN_WRITERS = {
    "mercs.cpp": "ja2_save_merc_availability_write",
    "LuaInitNPCs.cpp": "ja2_save_lua_globals_write",
    "SaveLoadScreen.cpp": "ja2_save_autosave_slots_write",
    "email.cpp": "ja2_save_email_data_write",
    "Map Screen Interface Map.cpp": "ja2_save_hidden_towns_write",
    "BriefingRoom_Data.cpp": "ja2_save_briefing_write",
    "Encyclopedia_new.cpp": "ja2_save_encyclopedia_write",
    "Rebel Command.cpp": "ja2_save_rebel_write",
}
SAVE_CAMPAIGN_READERS = {
    "mercs.cpp": "ja2_save_merc_availability_read",
    "Soldier Profile.cpp": "ja2_save_profile_types_read",
    "LuaInitNPCs.cpp": "ja2_save_lua_globals_read",
    "Vehicles.cpp": "ja2_save_obsolete_vehicles_read",
    "SaveLoadScreen.cpp": "ja2_save_autosave_slots_read",
    "email.cpp": "ja2_save_email_versions_read",
    "Map Screen Interface Map.cpp": "ja2_save_hidden_towns_read",
    "BriefingRoom_Data.cpp": "ja2_save_briefing_read",
    "Encyclopedia_new.cpp": "ja2_save_encyclopedia_read",
}
SAVE_COMBAT_READERS = {
    "bullets.cpp": "ja2_save_bullets_read",
    "physics.cpp": "ja2_save_physics_read",
    "Air Raid.cpp": "ja2_save_air_raid_read",
    "TeamTurns.cpp": "ja2_save_team_turns_read",
    "Explosion Control.cpp": "ja2_save_explosions_read",
}
SAVE_STRATEGIC_READERS = {
    "Strategic Town Loyalty.cpp": "ja2_save_town_loyalty_read",
    "Creature Spreading.cpp": "ja2_save_creatures_read",
    "LightEffects.cpp": "ja2_save_light_effects_read",
    "Interface Items.cpp": "ja2_save_item_cursor_read",
    "Civ Quotes.cpp": "ja2_save_civ_quotes_read",
}
SAVE_CURSOR = {"ja2_save_cursor_source"}
SAVE_PHYSICS = {"ja2_save_physics_step", "ja2_save_physics_write"}
SAVE_CORPSES = {"ja2_save_map_corpses_" + op for op in ("save", "load", "append", "sector_save", "sector_load")}
SAVE_REVEALED = {"ja2_save_map_revealed_" + op for op in ("save", "load", "set_bit", "apply", "capture")}
SAVE_REPLAY = {"ja2_save_map_replay_load"}
SAVE_ROOFS = {"ja2_save_map_replay_roof", "ja2_save_map_replay_on_roof"}
SAVE_REWRITE = {"ja2_save_map_rewrite_graphic", "ja2_save_map_rewrite_openable"}
SAVE_RECORD = {"ja2_save_map_record_" + op for op in (
    "add_struct", "add_object", "remove_object", "remove_struct", "remove_roof", "remove_on_roof",
    "mines", "remove_mine", "sector_add_struct", "sector_add_object",
    "sector_remove_struct", "sector_remove_object", "exit_grid", "openable", "window")}
SAVE_APPLY = {"ja2_save_map_apply_" + op for op in (
    "blood", "add_mine", "remove_mine", "damage", "decal", "window", "openable")}
SAVE_CACHE = {"ja2_save_map_cache_" + op for op in ("enable", "get", "open", "write", "close", "save")}
SAVE_DOORS = {"ja2_save_map_doors_" + op for op in (
    "trash_table", "save_table", "load_table", "trash_status", "save_status", "load_status")}
SAVE_TABLES = {"ja2_save_table_layout", "ja2_save_table_layout_confirm"}
SAVE_SMOKE = {"ja2_save_legacy_smoke", "ja2_save_write_map_smoke", "ja2_save_read_map_smoke"}
SAVE_LIGHT = {"ja2_save_write_map_light", "ja2_save_read_map_light"}
SAVE_NPC = {"ja2_save_npc_replacement", "ja2_save_npc_replacement_confirm",
            "ja2_save_npc_quotes", "ja2_save_npc_quotes_confirm", "ja2_save_expand_npc_script",
            "ja2_save_npc_quotes_write", "ja2_save_backup_quotes_write",
            "ja2_save_quote_block_read", "ja2_save_quote_slot_read", "ja2_save_replace_quotes_read", "ja2_save_main_quotes_read", "ja2_save_backup_quotes_read"}
SAVE_DEALER_READERS = {"ja2_save_dealer_count_read", "ja2_save_dealer_restore_read",
                       "ja2_save_dealer_special_read", "ja2_save_dealer_inventory_read"}
SAVE_CLOCK = {"ja2_save_clock_write", "ja2_save_clock_read"}
SAVE_LAPTOP = {"ja2_save_laptop_write", "ja2_save_laptop_read"}
SAVE_IO = SAVE_DEALER_READERS | {"ja2_save_restore_file", "ja2_save_load_mail",
    "ja2_save_soldier_table_read", "ja2_save_tactical_read", "ja2_save_profile_table_read", "ja2_save_profile_inventory_read",
                                  "ja2_save_profile_opinions_read", "ja2_save_object_shell_read",
                                  "ja2_save_filename", "ja2_save_field", "ja2_save_read",
           "ja2_save_delivery_action",
           "ja2_save_campaign_block", "ja2_save_campaign_block_confirm",
           "ja2_save_merc_intro", "ja2_save_merc_intro_confirm",
           "ja2_save_cancel_orders", "ja2_save_cancel_orders_confirm",
           "ja2_save_tixa_map", "ja2_save_tixa_map_confirm",
           "ja2_save_merc_day", "ja2_save_merc_day_confirm",
           "ja2_save_merc_index", "ja2_save_merc_index_confirm",
           "ja2_save_input_flow", "ja2_save_input_flow_confirm",
           "ja2_save_header_flow", "ja2_save_header_flow_confirm",
           "ja2_save_gate_step", "ja2_save_gate_step_confirm",
           "ja2_save_prefix_step", "ja2_save_prefix_step_confirm",
           "ja2_save_chain_step", "ja2_save_chain_step_confirm",
           "ja2_save_handoff_step", "ja2_save_handoff_step_confirm",
           "ja2_save_pool_route", "ja2_save_pool_route_confirm",
           "ja2_save_teardown_plan", "ja2_save_teardown_plan_confirm",
           "ja2_save_inventory_init_plan", "ja2_save_inventory_init_plan_confirm",
           "ja2_save_tactical_clock_plan", "ja2_save_tactical_clock_plan_confirm",
           "ja2_save_writer_tail_plan", "ja2_save_writer_tail_plan_confirm",
           "ja2_save_writer_campaign_plan", "ja2_save_writer_campaign_plan_confirm",
           "ja2_save_writer_postal_plan", "ja2_save_writer_postal_plan_confirm",
           "ja2_save_writer_combat_plan", "ja2_save_writer_combat_plan_confirm",
           "ja2_save_writer_militia_plan", "ja2_save_writer_militia_plan_confirm",
           "ja2_save_writer_quest_plan", "ja2_save_writer_quest_plan_confirm",
           "ja2_save_writer_laptop_plan", "ja2_save_writer_laptop_plan_confirm",
           "ja2_save_writer_prefix_plan", "ja2_save_writer_prefix_plan_confirm",
           "ja2_save_writer_fixed_plan", "ja2_save_writer_fixed_plan_confirm",
           "ja2_save_writer_tables_plan", "ja2_save_writer_tables_plan_confirm",
           "ja2_save_return_plan", "ja2_save_return_plan_confirm",
           "ja2_save_header_sector_plan", "ja2_save_header_sector_plan_confirm",
           "ja2_save_description_plan", "ja2_save_description_plan_confirm",
           "ja2_save_header_state_plan", "ja2_save_header_state_plan_confirm",
           "ja2_save_entry_plan", "ja2_save_entry_plan_confirm",
           "ja2_save_load_return_plan", "ja2_save_load_return_plan_confirm",
           "ja2_save_section_final_plan", "ja2_save_section_final_plan_confirm",
           "ja2_save_key_mines_plan", "ja2_save_key_mines_plan_confirm",
           "ja2_save_quest_npc_plan", "ja2_save_quest_npc_plan_confirm",
           "ja2_save_group_maps_plan", "ja2_save_group_maps_plan_confirm",
           "ja2_save_soldier_mail_plan", "ja2_save_soldier_mail_plan_confirm",
           "ja2_save_event_prefix_plan", "ja2_save_event_prefix_plan_confirm",
           "ja2_save_pool_step", "ja2_save_pool_step_confirm",
           "ja2_save_entry_alternate", "ja2_save_entry_alternate_confirm",
           "ja2_save_entry_world", "ja2_save_entry_world_confirm",
           "ja2_save_entry_sector", "ja2_save_entry_sector_confirm",
           "ja2_save_entry_heli", "ja2_save_entry_heli_confirm",
           "ja2_save_restore_sector", "ja2_save_restore_sector_confirm",
           "ja2_save_restore_light", "ja2_save_restore_light_confirm",
           "ja2_save_end_load", "ja2_save_end_load_confirm",
           "ja2_save_restore_lock", "ja2_save_restore_lock_confirm",
           "ja2_save_restore_visibility", "ja2_save_restore_visibility_confirm",
           "ja2_save_pending_teams", "ja2_save_pending_teams_confirm",
           "ja2_save_relocate_pilot", "ja2_save_relocate_pilot_confirm",
           "ja2_save_pilot_location", "ja2_save_pilot_location_confirm",
           "ja2_save_legacy_mercs", "ja2_save_legacy_mercs_confirm",
           "ja2_save_refuel_sites", "ja2_save_refuel_sites_confirm",
           "ja2_save_speck_payments", "ja2_save_speck_payments_confirm",
           "ja2_save_raid_start", "ja2_save_raid_start_confirm",
           "ja2_save_resume_plan", "ja2_save_resume_plan_confirm",
           "ja2_save_inventory_load", "ja2_save_inventory_load_confirm",
           "ja2_save_reinforcement_bound", "ja2_save_reinforcement_bound_confirm",
           "ja2_save_reinforcement_turn", "ja2_save_reinforcement_turn_confirm",
           "ja2_save_player_control", "ja2_save_player_control_confirm",
           "ja2_save_drop_disguise", "ja2_save_drop_disguise_confirm",
           "ja2_save_final_action", "ja2_save_final_action_confirm",
           "ja2_save_section_action", "ja2_save_section_action_confirm",
           "ja2_save_general_write", "ja2_save_general_layout", "ja2_save_general_restore",
           "ja2_save_general_layout_confirm", "ja2_save_general_restore_confirm",
           "ja2_save_knowledge_bytes", "ja2_save_knowledge_bytes_confirm", "ja2_save_dealer_status_count",
           "ja2_save_opponent_write",
           "ja2_save_opponents_read", "ja2_save_watched_read", "ja2_save_prerandom_read", "ja2_save_meanwhile_read",
           "ja2_save_merc_profiles_write", "ja2_save_merc_profile_write",
           "ja2_save_soldiers_write", "ja2_save_soldier_write", "ja2_save_merc_path_write",
           "ja2_save_embedded_write",
           "ja2_save_file_next", "ja2_save_file_next_confirm", "ja2_save_restore_next", "ja2_save_embedded_step",
           "ja2_save_restore_next_checked", "ja2_save_embedded_step_checked",
           "ja2_save_soldier_body_187", "ja2_save_soldier_body_prefix_187",
           "ja2_save_soldier_prefix_187", "ja2_save_soldier_checked_prefix_187",
           "ja2_save_soldier_target_187", "ja2_save_soldier_target_187_checked",
           "ja2_save_soldier_span_187",
           "ja2_save_file_mail_span_187", "ja2_save_file_mail_prefix_checked_187",
           "ja2_save_strategic_span_187", "ja2_save_strategic_prefix_checked_187",
           "ja2_save_map_knowledge_span_187", "ja2_save_map_knowledge_prefix_checked_187",
           "ja2_save_dialogue_span_187", "ja2_save_dialogue_prefix_checked_187",
           "ja2_save_dealer_item", "ja2_save_dealer_item_confirm", "ja2_save_dealer_status_count_confirm",
           "ja2_save_dealer_span_187", "ja2_save_dealer_prefix_checked_187",
           "ja2_save_general_span_187", "ja2_save_general_prefix_checked_187",
           "ja2_save_flight_span_187", "ja2_save_flight_prefix_checked_187",
           "ja2_save_turn_span_187", "ja2_save_turn_prefix_checked_187",
           "ja2_save_explosion_span_187", "ja2_save_explosion_prefix_checked_187",
           "ja2_save_garrison_links", "ja2_save_garrison_count", "ja2_save_garrison_links_checked", "ja2_save_garrison_count_checked", "ja2_save_strategic_ai_span_187",
           "ja2_save_strategic_ai_prefix_checked_187", "ja2_save_strategic_ai_prefix_recheck_187",
           "ja2_save_cursor_span_187", "ja2_save_cursor_prefix_checked_187",
           "ja2_save_backup_span_187", "ja2_save_backup_prefix_checked_187",
           "ja2_save_order_bytes", "ja2_save_renewal_count", "ja2_save_order_bytes_checked", "ja2_save_renewal_count_checked", "ja2_save_delivery_span_187", "ja2_save_delivery_prefix_checked_187",
           "ja2_save_postal_span_187", "ja2_save_postal_prefix_checked_187",
           "ja2_save_campaign_span_187", "ja2_save_campaign_prefix_checked_187",
           "ja2_save_history_span_187", "ja2_save_history_prefix_checked_187",
           "ja2_save_division_span_187", "ja2_save_division_prefix_checked_187",
           "ja2_save_militia_span_187", "ja2_save_militia_prefix_checked_187",
           "ja2_save_pool_span_187", "ja2_save_pool_prefix_checked_187",
           "ja2_save_rebel_events_187", "ja2_save_rebel_events_prefix_checked_187",
           "ja2_save_rebel_span_187", "ja2_save_rebel_prefix_checked_187",
           "ja2_save_soldier_path_count", "ja2_save_soldier_waypoint", "ja2_save_merc_path_read",
           "ja2_save_soldier_slot", "ja2_save_soldier_keys",
           "ja2_save_soldier_slot_checked", "ja2_save_soldier_keys_checked",
           "ja2_save_nested_minimum", "ja2_save_profile_items", "ja2_save_profile_item",
           "ja2_save_profile_checksum_187",
           "ja2_save_profile_prefix", "ja2_save_profile_span", "ja2_save_profile_prefix_checked", "ja2_save_profile_span_checked",
           "ja2_save_opinion_columns", "ja2_save_expand_opinion",
           "ja2_save_profile_count", "ja2_save_profile_action",
           "ja2_save_profile_count_checked", "ja2_save_profile_action_checked",
           "ja2_save_input_capacity", "ja2_save_input_length",
           "ja2_save_completion", "ja2_save_load_slot", "ja2_save_load_slot_confirm", "ja2_save_option_source",
           "ja2_save_fixed_span", "ja2_save_event_span",
           "ja2_save_option_source_checked", "ja2_save_option_source_confirm",
           "ja2_save_load_preflight_checked", "ja2_save_load_preflight_confirm",
           "ja2_save_load_failure_message_checked", "ja2_save_load_failure_message_confirm",
           "ja2_save_fixed_span_checked", "ja2_save_fixed_span_confirm",
           "ja2_save_event_span_checked", "ja2_save_event_span_confirm", "ja2_save_laptop_span",
           "ja2_save_laptop_span_checked",
           "ja2_save_load_preflight", "ja2_save_load_failure_message", "ja2_save_tactical_teams", "ja2_save_tactical_teams_confirm",
           "ja2_save_mail_count", "ja2_save_mail_subject",
           "ja2_save_mail_decode", "ja2_save_mail_body", "ja2_save_world_item_encode", "ja2_save_world_item_decode", "ja2_save_world_io", "ja2_save_object_write", "ja2_save_object_read",
           "ja2_save_cursor_write",
           "ja2_save_dealer_item_write", "ja2_save_real_object_write"}
SAVE_LEAVE = {"ja2_save_leave_action", "ja2_save_leave_write", "ja2_save_leave_fields_read", "ja2_save_leave_list_read"}
SAVE_INVENTORY = {"ja2_save_pool_write", "ja2_save_pool_read", "ja2_save_pool_extent", "ja2_save_late_pool", "ja2_save_held_pool", "ja2_save_pool_capture", "ja2_save_inventory_slots", "ja2_save_pool_read_plan",
                  "ja2_save_pool_pages_encode", "ja2_save_pool_pages_decode",
                  "ja2_save_pool_count_encode"}
SAVE_CANDIDATE = {"ja2_save_candidate_" + op for op in (
    "begin", "open", "write", "seek", "prepare_close", "sync", "close", "review", "pair", "abort")}
SAVE_BUFFER = {"ja2_save_read", "ja2_save_elements"}
SAVE_MESSAGES = {"ja2_save_message_" + op for op in (
    "plan", "length", "decode", "encode", "write", "range", "push",
    "age_line", "start_y", "count_begin", "line_y", "resume", "quote_expired", "display",
)}
SAVE_SCROLL = {"ja2_save_message_scroll"}
SAVE_SECTOR_LIST = {"ja2_save_sector_" + op for op in ("encode", "decode", "search", "write")}
SAVE_KNOWLEDGE_WRITERS = {"ja2_save_knowledge_write", "ja2_save_lua_write"}
SAVE_SECTOR_FLAGS = {"ja2_save_sector_" + op for op in ("index", "search", "flags", "visit", "file", "file_confirm")} | {"ja2_save_map_temp_write"}
SAVE_SECTOR_FLAGS.update("ja2_save_map_" + op for op in ("next", "visit", "load", "add", "retrieve"))
SAVE_FLOW = {"ja2_save_sector_flow_" + op for op in ("save", "load", "get", "get_at", "set", "set_at")}
SAVE_SECTOR_TRANSFER = {"ja2_save_sector_transfer_" + op for op in ("movable", "world", "objects", "reach", "load")}
SAVE_NPC_TEMP = {"ja2_save_npc_temp_" + op for op in ("profiles", "init", "save", "load", "change")}
SAVE_WORLD_MAP = {"ja2_save_world_map_" + op for op in ("panic", "save", "terrorists", "queen", "refresh", "load", "item")}
SAVE_MAP_NESTED = {"ja2_save_map_nested_" + op for op in ("lbe", "placement", "stack", "object", "inventory")}
SAVE_PLACEMENT = {"ja2_save_placement_" + op for op in ("init", "kill", "add", "remove", "basic", "load")}
SAVE_ORDER = {"ja2_save_order_" + op for op in ("count", "sort", "original", "alternate", "profile16", "profile8")}
SAVE_LINKS = {"ja2_save_links_" + op for op in ("save", "legacy", "enemy", "civilian", "look")}
SAVE_PRESERVED = {"ja2_save_preserved_" + op for op in ("enemy", "civilian", "count")}
SAVE_POOL_GRAPHIC = {"ja2_save_pool_graphic_" + op for op in ("add", "remove", "loop", "handle", "toggle")}
SAVE_POOL_MOVE = {"ja2_save_pool_move_" + op for op in ("clear", "unburied", "remove", "transfer", "drag")}
SAVE_POOL_INSERT = {"ja2_save_pool_insert_" + op for op in ("start", "finish", "add", "indexed", "internal")}
SAVE_POOL_LOCATOR = {"ja2_save_pool_locator_" + op for op in
                     ("set", "callback", "free", "recount", "add", "remove", "handle")}
SAVE_POOL_VISIBILITY = {"ja2_save_pool_visibility_" + op for op in
                     ("look", "reveal", "loop", "obscured", "on", "hidden", "adjust")}
SAVE_POOL_ACCESS = {"ja2_save_pool_access_" + op for op in
                    ("exists", "type", "marbles", "count", "visible", "display", "pickup")}
SAVE_POOL_QUERY = {"ja2_save_pool_query_" + op for op in
                   ("class", "index", "any", "all", "structure", "height", "lookup", "ground", "roof")}
SAVE_SECTOR_FLAGS.update(SAVE_CORPSES | SAVE_FLOW | SAVE_SECTOR_TRANSFER | SAVE_NPC_TEMP)
SAVE_WORLD_SLOTS = {"ja2_save_world_slots_" + op for op in ("free", "used", "resize", "add", "remove")}
SAVE_WORLD_BOMBS = {"ja2_save_world_bombs_" + op for op in
                    ("free", "used", "add", "remove", "remove_item", "find", "buried", "tripwire")}
SAVE_WORLD_STORE = {"ja2_save_world_store_" + op for op in
                    ("find", "contains", "add", "remove", "update", "clear", "amount", "prune")}
SAVE_SECTOR_FLAGS.update("ja2_save_map_items_" + op for op in ("save", "load", "count", "restore", "flush"))
SAVE_SCHEDULE = {"ja2_save_schedule_" + op for op in (
    "list_read", "load", "load_retry", "load_confirm", "publication", "publication_confirm",
    "write", "order", "pair", "morning", "awake", "empty")}
SAVE_PATROL = {"ja2_save_patrol_" + op for op in ("slots", "encode", "count", "group", "node", "write")}
SAVE_PATROL.add("ja2_save_militia_paths_read")
SAVE_VEHICLE = {"ja2_save_vehicle_" + op for op in (
    "encode", "decode", "count", "slot", "groups", "write", "movement_write")}
SAVE_VEHICLE.update({"ja2_save_vehicles_read", "ja2_save_legacy_vehicle_groups_read",
                     "ja2_save_pending_vehicle_groups_read"})
SAVE_ROSTER = {"ja2_save_roster_slots", "ja2_save_roster_rows", "ja2_save_roster_sector"}
SAVE_SQUADS = {"ja2_save_squad_encode", "ja2_save_squad_decode", "ja2_save_squad_order", "ja2_save_squads_read"}
SAVE_MOVEMENT = {"ja2_save_movement_encode", "ja2_save_movement_decode", "ja2_save_movement_layout",
                 "ja2_save_movement_write", "ja2_save_movement_groups_read", "ja2_save_player_group_read",
                 "ja2_save_enemy_group_read", "ja2_save_waypoints_read"}
SAVE_GROUPS = {"ja2_save_group_capacity", "ja2_save_group_allocate", "ja2_save_group_mark"}
SAVE_DOSSIER = {"ja2_save_dossier_encode", "ja2_save_dossier_decode", "ja2_save_dossier_unread"}
SAVE_LEDGER = {"ja2_save_ledger_count", "ja2_save_ledger_last"}
SAVE_HISTORY = {"ja2_save_history_encode", "ja2_save_history_decode", "ja2_save_history_page"} | SAVE_LEDGER
SAVE_FINANCE = {"ja2_save_finance_encode", "ja2_save_finance_decode", "ja2_save_finance_page",
                "ja2_save_finance_scan", "ja2_save_finance_sum", "ja2_save_finance_debits",
                "ja2_save_posting", "ja2_save_cash_pack", "ja2_save_cash_unpack"} | SAVE_LEDGER
SAVE_HEADERS = {"ja2_save_header_route", "ja2_save_quick_load", "ja2_save_fade_pause", "ja2_save_retry_schedules", "ja2_save_failure_route",
                "ja2_save_read_header", "ja2_save_scan", "ja2_save_slot", "ja2_save_hint", "ja2_save_select", "ja2_save_layout", "ja2_save_turn", "ja2_save_shortcut", "ja2_save_navigate", "ja2_save_header", "ja2_save_version"}
EVENT_QUEUE = {"ja2_event_schedule", "ja2_event_follow", "ja2_event_due", "ja2_event_allowed",
               "ja2_event_step", "ja2_event_tail", "ja2_event_remove",
               "ja2_event_record_encode", "ja2_event_record_decode"}
EVENT_WORLD = {"ja2_event_" + op for op in ("clock", "minutes", "minute_of_day", "day_start",
                                            "day_minutes", "midnight", "daylight", "resolution", "rate",
                                            "tick", "finish", "clock_encode", "clock_decode",
                                            "level", "pause", "running", "begin", "commit", "tomorrow",
                                            "player_pause", "pause_mask", "clock_rect", "pause_box",
                                            "compression")}
EVENT_STANDING = {"ja2_event_" + op for op in ("loss_rate", "reputation", "exceeds", "low_morale", "debt", "inactive", "activity", "patience", "carry_visits",
                                                        "notice", "complaint")}
EVENT_MAP = {"ja2_event_time_request"}
EVENT_ENVIRONMENT = {"ja2_event_daylight_plan", "ja2_event_temperature", "ja2_event_sector_temperature",
                     "ja2_event_sprite_power", "ja2_event_ambient_light", "ja2_event_weather_light",
                     "ja2_event_local_weather", "ja2_event_forecast_day", "ja2_event_weather_sector",
                     "ja2_event_change_weather", "ja2_event_weather_loop",
                     "ja2_event_lightning_initial", "ja2_event_lightning_tick", "ja2_event_lightning_turn"}

LAPTOP_STATES = {"ja2_laptop_" + name for name in
                 ("bookmarks", "queue_init", "queue_open", "queue_last", "restore", "tab",
                  "visit", "subpage", "show", "hint", "load", "title", "disk", "exit")}
LAPTOP_ROSTER = {"ja2_laptop_sort_init", "ja2_laptop_select", "ja2_laptop_sort"}
LAPTOP_KEYS = {"ja2_laptop_aim_key"}
LAPTOP_FACES = LAPTOP_KEYS | {"ja2_laptop_page", "ja2_laptop_page_label", "ja2_laptop_face"}
LAPTOP_MEMBER = {"ja2_laptop_member_move", "ja2_laptop_member_contact", "ja2_laptop_member_color",
                 "ja2_laptop_video_title", "ja2_laptop_video_frame", "ja2_laptop_video_speech",
                 "ja2_laptop_noise_tick", "ja2_laptop_noise_sample", "ja2_laptop_noise_frame",
                 "ja2_laptop_availability", "ja2_laptop_attitude", "ja2_laptop_annoyed", "ja2_laptop_expiry",
                 "ja2_laptop_consent",
                 "ja2_laptop_price", "ja2_laptop_lights", "ja2_laptop_terms",
                 "ja2_laptop_contract", "ja2_laptop_outcome", "ja2_laptop_booking"}
LAPTOP_ADAPTERS = {"WordWrap.cpp": {"ja2_laptop_paper_" + op for op in ("adjust", "measure", "height")} | {"ja2_laptop_paint_" + op for op in ("text", "shadow", "rows")} | {"ja2_laptop_flow_lines", "ja2_laptop_wrap_run", "ja2_laptop_trim_strip", "ja2_laptop_trim_prefix"},
                   "files.cpp": ({"ja2_laptop_reader_" + op for op in ("select", "turn", "buttons")}
                           | {"ja2_laptop_document_" + op for op in ("add", "read", "clear", "head", "next")}
                           | {"ja2_laptop_shelf_" + op for op in ("push", "find", "initial", "clear")}
                           | {"ja2_laptop_archive_insert", "ja2_laptop_archive_row", "ja2_laptop_archive_region"}
                           | {"ja2_laptop_catalog_event", "ja2_laptop_catalog_valid"}
                           | {"ja2_laptop_paper_adjust", "ja2_laptop_paper_measure"}),
                   "email.cpp": ({"ja2_laptop_inbox_" + op for op in ("clear", "add", "page", "step")}
                                  | {"ja2_laptop_mail_" + op for op in ("swap", "unread", "notice", "begin", "first")}
                                  | {"ja2_laptop_letter_" + op for op in ("add", "get", "clear", "fits", "layout", "buttons")}
                                  | {"ja2_laptop_post_" + op for op in ("scan", "header", "remove")}
                                  | {"ja2_laptop_controls_" + op for op in ("sort", "pointer", "button", "page")}
                                  | {"ja2_laptop_envelope_" + op for op in ("row", "reduce")}
                                  | {"ja2_laptop_folio_" + op for op in ("append", "get")}
                                  | {"ja2_laptop_origin_" + op for op in ("plan", "row")}),
                   "laptop.cpp": LAPTOP_STATES, "AimSort.cpp": LAPTOP_ROSTER | LAPTOP_KEYS,
                   "aim.cpp": LAPTOP_KEYS, "AimFacialIndex.cpp": LAPTOP_FACES, "AimMembers.cpp": LAPTOP_MEMBER,
                   "Merc Hiring.cpp": {"ja2_laptop_availability", "ja2_laptop_arrival",
                                       "ja2_laptop_first_arrival", "ja2_laptop_contract_days",
                                       "ja2_laptop_contract_end", "ja2_laptop_employment"},
                   "Merc Contract.cpp": {"ja2_laptop_due_hour", "ja2_laptop_due_day", "ja2_laptop_due_check"},
                   "Soldier Profile.cpp": {"ja2_laptop_consent"}}

MAP_ADAPTERS = {
    "Map Screen Interface Border.cpp": {"ja2_map_filters", "ja2_map_items", "ja2_map_display",
                                        "ja2_map_air_action", "ja2_map_border"},
    "mapscreen.cpp": {"ja2_map_view", "ja2_map_hit", "ja2_map_sort_mode", "ja2_map_sort_pair",
                       "ja2_map_sort_location", "ja2_map_sort_expiry",
                       "ja2_map_rows", "ja2_map_scroll", "ja2_map_modifier", "ja2_map_group"},
    "Map Screen Interface Map.cpp": {"ja2_map_screen"},
    "Map Screen Interface Bottom.cpp": {"ja2_map_message_bar", "ja2_map_message_target", "ja2_map_message_button",
                                       "ja2_map_time_click", "ja2_map_time_guard", "ja2_map_time_enabled",
                                       "ja2_map_time_mask", "ja2_map_time_flash"},
    "Map Screen Interface.cpp": {"ja2_map_select", "ja2_map_counts", "ja2_map_walk",
                                 "ja2_map_refresh", "ja2_map_highlight",
                                 "ja2_map_arrow_origin", "ja2_map_arrow_y", "ja2_map_arrow_row"},
}


INI_READER = {"ja2_ini_i32", "ja2_ini_u32", "ja2_ini_f32", "ja2_ini_f64", "ja2_ini_boolean",
              "ja2_ini_override_prefix", "ja2_ini_text_len", "ja2_ini_split_array", "ja2_ini_layer",
              "ja2_ini_numbers"}
INI_RUNTIME = {"ja2_ini_command", "ja2_ini_window_mode", "ja2_ini_display_target", "ja2_ini_ui_scale",
               "ja2_ini_mount", "ja2_ini_virtual_path"}
PLATFORM_FADE = {"ja2_platform_fade_" + suffix for suffix in ("request", "callback", "setup", "due", "step", "shade")}
PLATFORM_LOADING = {"ja2_platform_loading_" + key for key in ("id", "source", "field", "candidate", "render", "aspect", "rect")}
PLATFORM_PROGRESS = {"ja2_platform_progress_" + key for key in ("rect", "range", "offset", "title", "fill", "poll", "delay")}
PLATFORM_PROGRESS.update({"ja2_platform_panel_paint", "ja2_platform_panel_shades"})
PLATFORM_BINK = {"ja2_platform_bink_" + part for part in ("slot", "read", "start", "poll")}
PLATFORM_SMKPLAY = {"ja2_platform_smk_" + part for part in ("open", "slots", "close", "frame")}
PLATFORM_SMKAUDIO = {"ja2_platform_smk_audio", "ja2_platform_smk_wav"}
PLATFORM_PLAYER = {"ja2_platform_player_" + key for key in ("service", "state", "open")}
PLATFORM_INTRO = {"ja2_platform_intro_" + key for key in ("frame", "media", "event")}
PLATFORM_MENU = {"ja2_platform_menu_" + key for key in (
    "frame", "key", "button", "choice", "style", "toggle", "origin", "pictures", "geometry")}
PROFILES = {
    "platform": {
        "switch": "PLATFORM",
        "target": "p710_native_platform_tests",
        "additional_targets": ("p710_native_runtime", "p710_engine_Ja2", "p710_engine_Utils", "p710_movies"),
        "adapters": ("NativeRuntime.cpp", "gameloop.cpp", "Fade Screen.cpp", "Loading Screen.cpp",
                     "Animated ProgressBar.cpp", "MainMenuScreen.cpp", "jascreens.cpp", "Intro.cpp", "JA2 Splash.cpp",
                     "Cinematics.cpp", "NativeCinematicsBink.cpp"),
        "engine_targets": {"gameloop.cpp": "p710_engine_Ja2", "Fade Screen.cpp": "p710_engine_Ja2",
                           "Loading Screen.cpp": "p710_engine_Ja2", "Animated ProgressBar.cpp": "p710_engine_Utils",
                           "MainMenuScreen.cpp": "p710_engine_Ja2", "jascreens.cpp": "p710_engine_Ja2",
                           "Intro.cpp": "p710_engine_Ja2", "JA2 Splash.cpp": "p710_engine_Ja2",
                           "Cinematics.cpp": "p710_engine_Utils", "NativeCinematicsBink.cpp": "p710_movies"},
        "test": "native_platform_tests.cpp",
        "extra_tests": {"native_main_tests.cpp": "p710_native_main_tests",
                        "native_screen_tests.cpp": "p710_native_screen_tests",
                        "native_fade_tests.cpp": "p710_native_fade_tests",
                        "native_loading_tests.cpp": "p710_native_loading_tests",
                        "native_progress_tests.cpp": "p710_native_progress_tests",
                        "native_menu_tests.cpp": "p710_native_menu_tests",
                        "native_widgets_tests.cpp": "p710_native_widgets_tests",
                        "native_intro_tests.cpp": "p710_native_intro_tests",
                        "native_splash_tests.cpp": "p710_native_splash_tests",
                        "native_player_tests.cpp": "p710_native_player_tests",
                        "native_smkaudio_tests.cpp": "p710_native_smkaudio_tests",
                        "native_smkplay_tests.cpp": "p710_native_smkplay_tests",
                        "native_bink_tests.cpp": "p710_native_bink_tests"},
        "crate": "ja2_platform_ffi",
        "exclusive_header": "ja2_platform",
        "symbols": {"ja2_platform_step", "ja2_platform_main", "ja2_platform_screen"} | PLATFORM_FADE | PLATFORM_LOADING | PLATFORM_PROGRESS | PLATFORM_MENU | PLATFORM_INTRO | PLATFORM_PLAYER |
                   PLATFORM_SMKAUDIO | PLATFORM_SMKPLAY | PLATFORM_BINK | {"ja2_platform_boot", "ja2_platform_splash", "ja2_platform_logo"},
        "symbols_by_adapter": {"NativeRuntime.cpp": {"ja2_platform_step", "ja2_platform_main"},
                               "gameloop.cpp": {"ja2_platform_screen"}, "Fade Screen.cpp": PLATFORM_FADE,
                               "Loading Screen.cpp": PLATFORM_LOADING, "Animated ProgressBar.cpp": PLATFORM_PROGRESS,
                               "MainMenuScreen.cpp": PLATFORM_MENU,
                               "jascreens.cpp": {"ja2_platform_boot"}, "Intro.cpp": PLATFORM_INTRO | PLATFORM_PLAYER | {"ja2_platform_logo"},
                               "JA2 Splash.cpp": {"ja2_platform_splash"}, "Cinematics.cpp": PLATFORM_SMKAUDIO | PLATFORM_SMKPLAY,
                               "NativeCinematicsBink.cpp": PLATFORM_BINK},
        "common": {"platform.bink": "723 native bink checks passed",
                   "platform.smkplay": "407 native smkplay checks passed",
                   "platform.smkaudio": "1584 native smkaudio checks passed",
                   "platform.player": "453 native player checks passed",
                   "platform.splash": "3098 native splash checks passed",
                   "platform.intro": "6999 native intro checks passed",
                   "platform.widgets": "2241 native widgets checks passed",
                   "platform.menu": "32787 native menu checks passed",
                   "platform.progress": "4456 native progress checks passed",
                   "platform.loading": "109466 native loading checks passed",
                   "platform.fade": "3556 native fade checks passed",
                   "platform.screen": "14130 native screen checks passed",
                   "platform.main": "1943 native runtime checks passed",
                   "platform.lifecycle": "323534 native platform checks passed"},
        "dispatch": {"platform.bink_abi": "1206590 native bink checks passed",
                     "platform.bink_dispatch": "26 native bink checks passed",
                     "platform.smkplay_abi": "963072 native smkplay checks passed",
                     "platform.smkplay_dispatch": "276 native smkplay checks passed",
                     "platform.smkaudio_abi": "1884160 native smkaudio checks passed",
                     "platform.smkaudio_dispatch": "27 native smkaudio checks passed",
                     "platform.player_abi": "939009 native player checks passed",
                     "platform.player_dispatch": "193 native player checks passed",
                     "platform.splash_abi": "1067153 native splash checks passed",
                     "platform.splash_dispatch": "1004 native splash checks passed",
                     "platform.intro_abi": "853249 native intro checks passed",
                     "platform.intro_dispatch": "205 native intro checks passed",
                     "platform.widgets_abi": "288644 native widgets checks passed",
                     "platform.widgets_dispatch": "855 native widgets checks passed",
                     "platform.menu_abi": "139225 native menu checks passed",
                     "platform.menu_dispatch": "43 native menu checks passed",
                     "platform.progress_abi": "952820 native progress checks passed",
                     "platform.progress_dispatch": "272 native progress checks passed",
                     "platform.loading_abi": "17463388 native loading checks passed",
                     "platform.loading_dispatch": "442 native loading checks passed",
                     "platform.fade_abi": "473600 native fade checks passed",
                     "platform.fade_dispatch": "199 native fade checks passed",
                     "platform.screen_abi": "68084 native screen checks passed",
                     "platform.screen_dispatch": "294 native screen checks passed",
                     "platform.main_abi": "16777216 native runtime checks passed",
                     "platform.main_dispatch": "372 native runtime checks passed",
                     "platform.lifecycle_abi": "65536 native platform checks passed",
                     "platform.lifecycle_dispatch": "38 native platform checks passed"},
        "scope": "Haupteinstieg, Startphasen, Intro, Videoplayer, Bink-Dienst, SMK-Wiedergabe mit Tonspuren und Startbilder, Hauptmenü mit Eingaben, Schaltflächen und Spielstart, Schleifenbedingung, Bildschirmwechsel mit Hilfe und Ton, Ein- und Ausblenden, Auswahl und Ausgabe der Ladebilder, Fortschrittsbalken, Fehlerweitergabe, Plattformstart, Spieluhr und Abschaltung mit Teilstarts, Rückrufen und mehreren Fehlern.",
        "limit": "C++ hält den Dienstzustand, führt die Aufrufe aus und behandelt Ausnahmen. Der Komponententest ersetzt die Dienste durch überwachte Aufrufe.",
    },
    "map": {
        "switch": "MAP",
        "target": "p710_native_map_filter_tests",
        "adapters": tuple(MAP_ADAPTERS),
        "engine_targets": dict.fromkeys(MAP_ADAPTERS, "p710_engine_Strategic"),
        "test": "native_map_filter_tests.cpp",
        "crate": "ja2_map_ffi",
        "exclusive_header": "ja2_map",
        "symbols": set().union(*MAP_ADAPTERS.values()),
        "symbols_by_adapter": MAP_ADAPTERS,
        "common": {"strategic.map_filters": "PASS: 255201 map filter checks digest=0x8cc9d42f082b3536",
                   "strategic.map_display": "PASS: 147847 display checks digest=0x2449a14624ee3499",
                   "strategic.map_geometry": "PASS: 45684 geometry checks digest=0xab2155783582de33",
                   "strategic.map_roster": "PASS: 6063 roster checks digest=0x60197e8c476a205b",
                   "strategic.map_selection": "PASS: 32919 selection checks digest=0x216de2fa91f2e315",
                   "strategic.map_panel": "PASS: 34654 panel checks digest=0x87b490be0863691d",
                   "strategic.map_highlight": "PASS: 35234 highlight checks digest=0xae1947d6745e5b31",
                   "strategic.map_messages": "PASS: 151294 messages checks digest=0x35c4d2069819825e",
                   "strategic.map_time": "PASS: 21297 time checks digest=0x5426168a316e1e7f"},
        "dispatch": {"strategic.map_filters_dispatch": "PASS: 45 map filter dispatch checks",
                     "strategic.map_display_dispatch": "PASS: 37 display dispatch checks",
                     "strategic.map_geometry_dispatch": "PASS: 13 geometry dispatch checks",
                     "strategic.map_roster_dispatch": "PASS: 8 roster dispatch checks",
                     "strategic.map_selection_dispatch": "PASS: 30 selection dispatch checks",
                     "strategic.map_panel_dispatch": "PASS: 1070 panel dispatch checks",
                     "strategic.map_highlight_dispatch": "PASS: 88 highlight dispatch checks",
                     "strategic.map_messages_dispatch": "PASS: 77 messages dispatch checks",
                     "strategic.map_time_dispatch": "PASS: 31 time dispatch checks"},
        "scope": "Fünf Kartenfilter, vier Farbansichten, direkte Aktivierungen, Layout, Sektorkoordinaten, Sortierung, Navigation, Gruppenwahl, Sichtfenster, Hervorhebung und Auswahlpfeile der Teamliste sowie Meldungsleiste und Zeitsteuerung.",
        "limit": "C++ hält den Kartenzustand, fragt Sektoren ab und führt die Änderungen an der Oberfläche aus.",
    },
    "laptop": {
        "switch": "LAPTOP",
        "target": "p710_native_laptop_state_tests",
        "adapters": tuple(LAPTOP_ADAPTERS),
        "engine_targets": dict.fromkeys(LAPTOP_ADAPTERS, "p710_engine_Laptop") |
                          dict.fromkeys(("Merc Hiring.cpp", "Soldier Profile.cpp"), "p710_engine_Tactical") |
                          {"Merc Contract.cpp": "p710_engine_Strategic", "WordWrap.cpp": "p710_engine_Utils"},
        "test": "native_laptop_state_tests.cpp",
        "crate": "ja2_laptop_ffi",
        "exclusive_header": "ja2_laptop",
        "symbols": set().union(*LAPTOP_ADAPTERS.values()),
        "symbols_by_adapter": LAPTOP_ADAPTERS,
        "common": {"laptop.state": "PASS: 5293 laptop checks digest=0xd3205ce7f12d15c7",
                   "laptop.web": "PASS: 19279 web checks digest=0x383427dbca52f954",
                   "laptop.device": "PASS: 6927 device checks digest=0x946271e3f01dda66",
                   "laptop.roster": "PASS: 78422 roster checks digest=0xf82acad40f029818",
                   "laptop.nav": "PASS: 3972150 nav checks digest=0x2381a617176140a",
                   "laptop.member": "PASS: 207896 member checks digest=0x7dc8477874f8756e",
                   "laptop.conf": "PASS: 15175 conf checks digest=0xe4831d57b89265b8",
                   "laptop.noise": "PASS: 6656 noise checks digest=0x8a4ceadbd3788154",
                   "laptop.avail": "PASS: 104103 avail checks digest=0x94fcff06e4f75f45",
                   "laptop.consent": "PASS: 22821 consent checks digest=0x7a749e3bfbee356d",
                   "laptop.terms": "PASS: 24156 terms checks digest=0xaf1b0f2edc0b0cb1",
                   "laptop.hire": "PASS: 31785 hire checks digest=0xbe80045effc062db",
                   "laptop.due": "PASS: 141240 due checks digest=0x3b0f06a5028d977b",
                   "laptop.inbox": "PASS: 2763 inbox checks digest=0xb6e07ec70f6179bb",
                   "laptop.mail": "PASS: 4716 mail checks digest=0x3966303ba3c6eacb",
                   "laptop.letter": "PASS: 1876 letter checks digest=0x4b7ffe1dd7b5698d",
                   "laptop.reader": "PASS: 33962 reader checks digest=0xcd050a5444c777db",
                   "laptop.paper": "PASS: 58251 paper checks digest=0x6c8abc30e30a4d4e",
                   "laptop.document": "PASS: 11810 document checks digest=0x4ce159742067f9ae",
                   "laptop.catalog": "PASS: 441 catalog checks digest=0xd0c846caec18cf38",
                   "laptop.archive": "PASS: 1301 archive checks digest=0xa36a1ce4c89c387e",
                   "laptop.shelf": "PASS: 771 shelf checks digest=0xc6b87054e7a19a68",
                   "laptop.post": "PASS: 1391 post checks digest=0x6dc926196b83c550",
                   "laptop.controls": "PASS: 46461 controls checks digest=0x2199276ee5b683f9",
                   "laptop.envelope": "PASS: 104207 envelope checks digest=0xd7347ee01f7fc8f2",
                   "laptop.folio": "PASS: 23780 folio checks digest=0x1ce058d806563fba",
                   "laptop.origin": "PASS: 26438 origin checks digest=0xcc1706f729ccbb45",
                   "laptop.wrap": "PASS: 9987 wrap checks digest=0xffb948b2db8b5474",
                   "laptop.trim": "PASS: 1167 trim checks digest=0x57f016730fc7a5ec",
                   "laptop.paint": "PASS: 983162 paint checks digest=0x536b5ad8cdfac3fe",
                   "laptop.flow": "PASS: 552 flow checks digest=0x3ca957dc48bda60d",
                   "laptop.job": "PASS: 265522 job checks digest=0xc6e79f0a5da6a878"},
        "dispatch": {"laptop.state_dispatch": "PASS: 18 laptop dispatch checks",
                     "laptop.web_dispatch": "PASS: 5 web dispatch checks",
                     "laptop.device_dispatch": "PASS: 21 device dispatch checks",
                     "laptop.roster_dispatch": "PASS: 9 roster dispatch checks",
                     "laptop.nav_dispatch": "PASS: 1043 nav dispatch checks",
                     "laptop.member_dispatch": "PASS: 102 member dispatch checks",
                     "laptop.conf_dispatch": "PASS: 26 conf dispatch checks",
                     "laptop.noise_dispatch": "PASS: 38 noise dispatch checks",
                     "laptop.avail_dispatch": "PASS: 37 avail dispatch checks",
                     "laptop.consent_dispatch": "PASS: 25 consent dispatch checks",
                     "laptop.terms_dispatch": "PASS: 77 terms dispatch checks",
                     "laptop.hire_dispatch": "PASS: 30 hire dispatch checks",
                     "laptop.due_dispatch": "PASS: 40 due dispatch checks",
                     "laptop.inbox_dispatch": "PASS: 58 inbox dispatch checks",
                     "laptop.mail_dispatch": "PASS: 14 mail dispatch checks",
                     "laptop.letter_dispatch": "PASS: 658 letter dispatch checks",
                     "laptop.reader_dispatch": "PASS: 46 reader dispatch checks",
                     "laptop.paper_dispatch": "PASS: 88 paper dispatch checks",
                     "laptop.document_dispatch": "PASS: 14 document dispatch checks",
                     "laptop.catalog_dispatch": "PASS: 26 catalog dispatch checks",
                     "laptop.archive_dispatch": "PASS: 65 archive dispatch checks",
                     "laptop.shelf_dispatch": "PASS: 14 shelf dispatch checks",
                     "laptop.post_dispatch": "PASS: 51 post dispatch checks",
                     "laptop.controls_dispatch": "PASS: 15 controls dispatch checks",
                     "laptop.envelope_dispatch": "PASS: 50 envelope dispatch checks",
                     "laptop.folio_dispatch": "PASS: 16 folio dispatch checks",
                     "laptop.origin_dispatch": "PASS: 27 origin dispatch checks",
                     "laptop.wrap_dispatch": "PASS: 54 wrap dispatch checks",
                     "laptop.trim_dispatch": "PASS: 4 trim dispatch checks",
                     "laptop.paint_dispatch": "PASS: 41 paint dispatch checks",
                     "laptop.flow_dispatch": "PASS: 16 flow dispatch checks",
                     "laptop.job_dispatch": "PASS: 17 job dispatch checks"},
        "scope": "Lesezeichen, Warteschlange geöffneter Programme, Tabwechsel, Browser, Titelleiste, Leuchten, A.I.M.-Sortierung, Navigation, Dossier, Kontaktfenster, Bildstörungen, Verfügbarkeit, Vertragsgespräch, Vertragsauswahl, Buchung, Ankunft, Bindung, Vertragsfristen, Postfachseiten, Sortierung, Lesestatus, Nachrichtentexte, Dokumentennavigation, Seitenumbruch, Dokumentenspeicher, Zusatzdateien, Dokumentenliste, Katalogspeicher, Nachrichtenköpfe, Postfachbedienung, Postfachzeilen, Nachrichtenseiten, Textquellen, Textumbruch, Textkürzung und Zeilenlisten.",
        "limit": "Die Verwaltung der Listenknoten, Mausregionen, Laden, Schriftmessung und Zeichnen verbleiben in C++.",
    },
    "events": {
        "switch": "EVENTS",
        "target": "p710_native_event_time_tests",
        "adapters": ("Game Events.cpp", "Game Clock.cpp", "Map Screen Interface.cpp", "Strategic Status.cpp",
                     "environment.cpp"),
        "engine_targets": {"environment.cpp": "p710_engine_TileEngine"},
        "test": "native_event_time_tests.cpp",
        "extra_tests": {"native_environment_tests.cpp": "p710_native_environment_tests",
                        "native_light_cycle_tests.cpp": "p710_native_light_cycle_tests",
                        "native_weather_tests.cpp": "p710_native_weather_tests",
                        "native_forecast_tests.cpp": "p710_native_forecast_tests",
                        "native_atmosphere_tests.cpp": "p710_native_atmosphere_tests",
                        "native_lightning_tests.cpp": "p710_native_lightning_tests"},
        "crate": "ja2_event_ffi",
        "exclusive_header": "ja2_event",
        "symbols": EVENT_QUEUE | EVENT_WORLD | EVENT_MAP | EVENT_STANDING | EVENT_ENVIRONMENT,
        "symbols_by_adapter": {"Game Events.cpp": EVENT_QUEUE, "Game Clock.cpp": EVENT_WORLD,
                               "environment.cpp": EVENT_ENVIRONMENT,
                               "Map Screen Interface.cpp": EVENT_MAP,
                               "Strategic Status.cpp": EVENT_STANDING},
        "common": {"events.schedule": "PASS: 4952 event checks digest=0xcb19c82697fe3663",
                   "events.environment": "PASS: 822 environment checks digest=0x5ceee2794fb546d8",
                   "events.light_cycle": "PASS: 187 light cycle checks digest=0x35f37b39be9691c1",
                   "events.weather": "PASS: 22634 weather checks digest=0x46f1324c17f3f682",
                   "events.forecast": "PASS: 123 forecast checks digest=0x71cfa7cd4f5644fb",
                   "events.atmosphere": "PASS: 550 atmosphere checks digest=0x8dfa340c68fb7052",
                   "events.atmosphere_bounds": "PASS: 229 atmosphere bounds checks digest=0x26336d1649dd1a75",
                   "events.lightning": "PASS: 216 lightning checks digest=0x293f1b6a3a23a8b8",
                   "events.world": "PASS: 19988 world checks digest=0xc6ab2094014cb4",
                   "events.tick": "PASS: 5283 tick checks digest=0x311b2fd3e514826f",
                   "events.wire": "PASS: 4293 wire checks digest=0x758227bd3cf8c286",
                   "events.standing": "PASS: 1077504 standing checks digest=0xec2195f55229cc37",
                   "events.notice": "PASS: 890041 notice checks digest=0x3477ec1bbe80d3ec",
                   "events.speed": "PASS: 189540 speed checks digest=0x5e45a4f5a01d79d9",
                   "events.overlay": "PASS: 4367 overlay checks digest=0xc55d7791553d8040",
                   "events.queue": "PASS: 356 queue checks digest=0xe77aca1937128e8f",
                   "events.advance": "PASS: 12999 advance checks digest=0xa461a90167601ba",
                   "events.route": "PASS: 318 route checks digest=0x358f8d68fef4ba49",
                   "events.control": "PASS: 4788 control checks digest=0x2c5a0fe9736563d2"},
        "dispatch": {"events.schedule_dispatch": "PASS: 42 event dispatch checks",
                     "events.environment_abi": "PASS: 392 environment ABI checks",
                     "events.environment_dispatch": "PASS: 8 environment dispatch checks",
                     "events.light_cycle_abi": "PASS: 75008 light cycle ABI checks",
                     "events.light_cycle_dispatch": "PASS: 41 light cycle dispatch checks",
                     "events.weather_abi": "PASS: 66564 weather ABI checks digest=0x2955e7fdb862435e",
                     "events.weather_dispatch": "PASS: 354 weather dispatch checks digest=0x9c55eb3b6ad50870",
                     "events.forecast_abi": "PASS: 42 forecast ABI checks digest=0xf3d4420dd1602e40",
                     "events.forecast_dispatch": "PASS: 27 forecast dispatch checks digest=0x41aa1d2672264693",
                     "events.atmosphere_abi": "PASS: 1159 atmosphere ABI checks digest=0xe9602f960f9f2b5f",
                     "events.atmosphere_dispatch": "PASS: 123 atmosphere dispatch checks digest=0x73d644c07f2f566e",
                     "events.lightning_abi": "PASS: 73 lightning ABI checks digest=0xdf3257f8639336b9",
                     "events.lightning_dispatch": "PASS: 28 lightning dispatch checks digest=0xd89046a2830667b2",
                     "events.world_dispatch": "PASS: 18 world dispatch checks",
                     "events.tick_dispatch": "PASS: 37 tick dispatch checks",
                     "events.wire_dispatch": "PASS: 12 wire dispatch checks",
                     "events.standing_dispatch": "PASS: 224 standing dispatch checks",
                     "events.notice_dispatch": "PASS: 67 notice dispatch checks",
                     "events.speed_dispatch": "PASS: 10 speed dispatch checks",
                     "events.overlay_dispatch": "PASS: 32 overlay dispatch checks",
                     "events.queue_dispatch": "PASS: 512 queue dispatch checks",
                     "events.advance_dispatch": "PASS: 63 advance dispatch checks",
                     "events.route_dispatch": "PASS: 22 route dispatch checks",
                     "events.control_dispatch": "PASS: 17 control dispatch checks"},
        "scope": "Zeitplanung, Tageslicht und Temperaturen, Ereignisfolge, Löschregeln, Sperre während der Ausführung, Kalender, Taktübergänge, Pausen, Uhrenbereich und Pausendialog, Zeitstufen, Zeitbeschleunigung, Uhrfortschritt, Ansehen, Fortschrittsmeldungen und Aktivität, Uhrformat und Ereignisdaten im Spielstand.",
        "limit": "Verkettung, Pausenzustände, Speicherverwaltung und Aufrufe der Ereignisfunktionen bleiben in C++.",
    },
    "save": {
        "switch": "SAVE",
        "target": "p710_native_save_header_tests",
        "adapters": ("SaveLoadGame.cpp", "SaveLoadScreen.cpp", "BufferMan.cpp", "message.cpp",
                     "Game Clock.cpp", "laptop.cpp",
                     "Game Events.cpp", "Rebel Command.cpp", "ASD.cpp", "MilitiaIndividual.cpp", "DynamicDialogue.cpp", "PMC.cpp", "CampaignStats.cpp", "mercs.cpp", "LuaInitNPCs.cpp", "email.cpp", "Map Screen Interface Map.cpp", "BriefingRoom_Data.cpp", "Encyclopedia_new.cpp",
                     "Map Screen Interface.cpp", "Map Screen Interface Bottom.cpp", "history.cpp", "finances.cpp", "files.cpp",
                     "Strategic Movement.cpp", "Squads.cpp", "Vehicles.cpp", "MilitiaSquads.cpp", "Scheduling.cpp", "Soldier Profile.cpp",
                     "strategicmap.cpp", "Queen Command.cpp", "Quests.cpp", "Strategic Status.cpp", "Strategic Mines LUA.cpp", "NPC.cpp", "Keys.cpp", "Arms Dealer Init.cpp", "bullets.cpp",
                     "TeamTurns.cpp", "Strategic Town Loyalty.cpp", "Air Raid.cpp", "Creature Spreading.cpp", "Strategic AI.cpp", "Merc Contract.cpp",
                     "BobbyRMailOrder.cpp", "PostalService.cpp", "Civ Quotes.cpp",
                     "Interface Items.cpp", "physics.cpp", "Explosion Control.cpp", "SmokeEffects.cpp", "LightEffects.cpp",
                     "SaveLoadMap.cpp", "worldman.cpp", "Tactical Save.cpp", "World Items.cpp", "Handle Items.cpp",
                     "Soldier Init List.cpp", "Enemy Soldier Save.cpp",
                     "Map Screen Interface Map Inventory.cpp"),
        "engine_targets": {"SaveLoadGame.cpp": "p710_engine_Ja2", "SaveLoadScreen.cpp": "p710_engine_Ja2",
                           "Game Clock.cpp": "p710_engine_Strategic", "laptop.cpp": "p710_engine_Laptop",
                           "ASD.cpp": "p710_engine_Strategic", "MilitiaIndividual.cpp": "p710_engine_Strategic",
                           "Game Events.cpp": "p710_engine_Strategic", "Rebel Command.cpp": "p710_engine_Strategic",
                           "DynamicDialogue.cpp": "p710_engine_Tactical", "PMC.cpp": "p710_engine_Laptop",
                           "CampaignStats.cpp": "p710_engine_Laptop",
                           "mercs.cpp": "p710_engine_Laptop",
                           "LuaInitNPCs.cpp": "p710_engine_Strategic",
                           "email.cpp": "p710_engine_Laptop",
                           "Map Screen Interface Map.cpp": "p710_engine_Strategic",
                           "BriefingRoom_Data.cpp": "p710_engine_Laptop",
                           "Encyclopedia_new.cpp": "p710_engine_Laptop",
                           "BufferMan.cpp": "p710_engine_sgp", "message.cpp": "p710_engine_Utils",
                           "history.cpp": "p710_engine_Laptop", "finances.cpp": "p710_engine_Laptop",
                           "files.cpp": "p710_engine_Laptop",
                           "BobbyRMailOrder.cpp": "p710_engine_Laptop", "PostalService.cpp": "p710_engine_Laptop",
                           "Strategic Movement.cpp": "p710_engine_Strategic", "Squads.cpp": "p710_engine_Tactical",
                           "Vehicles.cpp": "p710_engine_Tactical",
                           "Soldier Profile.cpp": "p710_engine_Tactical",
                           "MilitiaSquads.cpp": "p710_engine_Strategic",
                           "Scheduling.cpp": "p710_engine_Strategic",
                           "Keys.cpp": "p710_engine_Tactical",
                           "bullets.cpp": "p710_engine_Tactical",
                           "Arms Dealer Init.cpp": "p710_engine_Tactical",
                           "SmokeEffects.cpp": "p710_engine_TileEngine",
                           "Interface Items.cpp": "p710_engine_Tactical",
                           "physics.cpp": "p710_engine_TileEngine",
                           "Explosion Control.cpp": "p710_engine_TileEngine",
                           "TeamTurns.cpp": "p710_engine_Tactical",
                           "Air Raid.cpp": "p710_engine_Tactical",
                           "Strategic Town Loyalty.cpp": "p710_engine_Strategic",
                           "Creature Spreading.cpp": "p710_engine_Strategic",
                           "Strategic AI.cpp": "p710_engine_Strategic",
                           "Merc Contract.cpp": "p710_engine_Strategic",
                           "LightEffects.cpp": "p710_engine_TileEngine",
                           "NPC.cpp": "p710_engine_TacticalAI",
                           "Civ Quotes.cpp": "p710_engine_Tactical",
                           "Strategic Mines LUA.cpp": "p710_engine_Strategic",
                           "Quests.cpp": "p710_engine_Strategic",
                           "Strategic Status.cpp": "p710_engine_Strategic",
                           "strategicmap.cpp": "p710_engine_Strategic", "Queen Command.cpp": "p710_engine_Strategic",
                           "Tactical Save.cpp": "p710_engine_Tactical",
                           "Soldier Init List.cpp": "p710_engine_Tactical",
                           "Enemy Soldier Save.cpp": "p710_engine_Tactical",
                           "World Items.cpp": "p710_engine_Tactical",
                           "Handle Items.cpp": "p710_engine_Tactical",
                           "worldman.cpp": "p710_engine_TileEngine",
                           "SaveLoadMap.cpp": "p710_engine_TileEngine",
                           "Map Screen Interface.cpp": "p710_engine_Strategic",
                           "Map Screen Interface Map Inventory.cpp": "p710_engine_Strategic",
                           "Map Screen Interface Bottom.cpp": "p710_engine_Strategic"},
        "test": "native_save_header_tests.cpp",
        "additional_targets": ("p710_native_effect_map_temp_tests", "p710_native_legacy_effect_save_tests",
                               "p710_native_door_temp_load_tests", "p710_native_map_corpse_tests",
                               "p710_native_map_revealed_tests", "p710_native_map_cache_tests",
                               "p710_native_map_apply_tests", "p710_native_map_record_tests",
                               "p710_native_map_rewrite_tests", "p710_native_map_replay_tests",
                               "p710_native_sector_flow_tests", "p710_native_world_store_tests",
                               "p710_native_world_bombs_tests", "p710_native_world_slots_tests",
                               "p710_native_sector_transfer_tests", "p710_native_npc_temp_tests", "p710_native_world_map_tests",
                               "p710_native_pool_query_tests", "p710_native_pool_access_tests",
                               "p710_native_pool_visibility_tests",
                               "p710_native_pool_locator_tests", "p710_native_pool_graphic_tests",
                               "p710_native_pool_move_tests", "p710_native_pool_insert_tests", "p710_native_world_map_load_tests",
                               "p710_native_map_nested_tests", "p710_native_placement_list_tests",
                               "p710_native_placement_order_tests", "p710_native_placement_links_tests",
                               "p710_native_preserved_count_tests"),
        "extra_tests": {"native_soldier_save_tests.cpp": "p710_native_soldier_save_tests",
                        "native_campaign_save_tests.cpp": "p710_native_campaign_save_tests",
                        "native_postload_save_tests.cpp": "p710_native_postload_save_tests",
                        "native_world_save_tests.cpp": "p710_native_world_save_tests",
                        "native_pilot_save_tests.cpp": "p710_native_pilot_save_tests",
                        "native_resume_modes_tests.cpp": "p710_native_resume_modes_tests",
                        "native_resume_save_tests.cpp": "p710_native_resume_save_tests",
                        "native_reinforce_save_tests.cpp": "p710_native_reinforce_save_tests",
                        "native_final_save_tests.cpp": "p710_native_final_save_tests",
                        "native_file_transfer_save_tests.cpp": "p710_native_file_transfer_save_tests",
                        "native_delivery_save_tests.cpp": "p710_native_delivery_save_tests",
                        "native_section_save_tests.cpp": "p710_native_section_save_tests",
                        "native_mine_save_tests.cpp": "p710_native_mine_save_tests",
                        "native_physics_save_tests.cpp": "p710_native_physics_save_tests",
                        "native_explosion_queue_save_tests.cpp": "p710_native_explosion_queue_save_tests",
                        "native_strategic_ai_save_tests.cpp": "p710_native_strategic_ai_save_tests",
                        "native_item_cursor_save_tests.cpp": "p710_native_item_cursor_save_tests",
                        "native_leave_item_save_tests.cpp": "p710_native_leave_item_save_tests",
                        "native_general_save_tests.cpp": "p710_native_general_save_tests",
                        "native_dealer_layout_save_tests.cpp": "p710_native_dealer_layout_save_tests",
                        "native_dealer_write_tests.cpp": "p710_native_dealer_write_tests",
                        "native_flight_write_tests.cpp": "p710_native_flight_write_tests",
                        "native_explosion_write_tests.cpp": "p710_native_explosion_write_tests",
                        "native_turn_write_tests.cpp": "p710_native_turn_write_tests",
                        "native_strategic_ai_write_tests.cpp": "p710_native_strategic_ai_write_tests",
                        "native_leave_write_tests.cpp": "p710_native_leave_write_tests",
                        "native_shipping_write_tests.cpp": "p710_native_shipping_write_tests",
                        "native_quotes_write_tests.cpp": "p710_native_quotes_write_tests",
                        "native_schedule_write_tests.cpp": "p710_native_schedule_write_tests",
                        "native_vehicle_write_tests.cpp": "p710_native_vehicle_write_tests",
                        "native_asd_militia_write_tests.cpp": "p710_native_asd_militia_write_tests",
                        "native_rebel_write_tests.cpp": "p710_native_rebel_write_tests",
                        "native_general_write_tests.cpp": "p710_native_general_write_tests",
                        "native_mines_write_tests.cpp": "p710_native_mines_write_tests",
                        "native_patrol_write_tests.cpp": "p710_native_patrol_write_tests",
                        "native_movement_write_tests.cpp": "p710_native_movement_write_tests",
                        "native_sector_write_tests.cpp": "p710_native_sector_write_tests",
                        "native_knowledge_write_tests.cpp": "p710_native_knowledge_write_tests",
                        "native_opponent_write_tests.cpp": "p710_native_opponent_write_tests",
                        "native_message_write_tests.cpp": "p710_native_message_write_tests",
                        "native_embedded_write_tests.cpp": "p710_native_embedded_write_tests",
                        "native_history_write_tests.cpp": "p710_native_history_write_tests",
                        "native_stats_write_tests.cpp": "p710_native_stats_write_tests",
                        "native_campaign_tables_tests.cpp": "p710_native_campaign_tables_tests",
                        "native_cursor_write_tests.cpp": "p710_native_cursor_write_tests",
                        "native_table_save_tests.cpp": "p710_native_table_save_tests",
                        "native_npc_script_save_tests.cpp": "p710_native_npc_script_save_tests",
                        "native_npc_save_tests.cpp": "p710_native_npc_save_tests",
                        "native_knowledge_save_tests.cpp": "p710_native_knowledge_save_tests",
                        "native_map_file_save_tests.cpp": "p710_native_map_file_save_tests",
                        "native_world_item_save_tests.cpp": "p710_native_world_item_save_tests",
                        "native_inventory_pool_save_tests.cpp": "p710_native_inventory_pool_save_tests",
                        "native_save_gate_tests.cpp": "p710_native_save_input_tests",
                        "native_save_prefix_tests.cpp": "p710_native_save_input_tests",
                        "native_save_chain_tests.cpp": "p710_native_save_input_tests",
                        "native_save_handoff_tests.cpp": "p710_native_save_input_tests",
                        "native_save_input_tests.cpp": "p710_native_save_input_tests",
                        "native_save_tactical_team_tests.cpp": "p710_native_save_tactical_team_tests",
                        "native_email_save_tests.cpp": "p710_native_email_save_tests",
                        "native_map_message_save_tests.cpp": "p710_native_map_message_save_tests",
                        "native_strategic_movement_save_tests.cpp": "p710_native_strategic_movement_save_tests",
                        "native_squad_save_tests.cpp": "p710_native_squad_save_tests",
                        "native_vehicle_save_tests.cpp": "p710_native_vehicle_save_tests",
                        "native_militia_movement_save_tests.cpp": "p710_native_militia_movement_save_tests",
                        "native_schedule_save_tests.cpp": "p710_native_schedule_save_tests",
                        "native_underground_sector_save_tests.cpp": "p710_native_underground_sector_save_tests",
                         "native_save_candidate_tests.cpp": "p710_native_save_candidate_tests"},
        "enabled_only": ("native_save_candidate_tests.cpp",),
        "crate": "ja2_save_ffi",
        "exclusive_header": "ja2_save",
        "symbols": SAVE_SMOKE | SAVE_LIGHT | set(SAVE_STRATEGIC_READERS.values()) | set(SAVE_COMBAT_READERS.values()) | set(SAVE_CAMPAIGN_READERS.values()) | SAVE_DIVISION_WRITERS | set(SAVE_ARCHIVE_WRITERS.values()) | SAVE_STATS_WRITERS | SAVE_HISTORY_READERS | SAVE_MISSION_READERS | SAVE_MAPSTATE_READERS | {"ja2_save_keys_read"} | set(SAVE_CAMPAIGN_WRITERS.values()) | {"ja2_save_dealer_write", "ja2_save_bullet_write", "ja2_save_explosion_write"} | SAVE_MINES | SAVE_TABLES | SAVE_PHYSICS | SAVE_CURSOR | SAVE_NPC | SAVE_IO | SAVE_LEAVE | SAVE_INVENTORY | SAVE_CANDIDATE | SAVE_HEADERS | SAVE_BUFFER | SAVE_MESSAGES | SAVE_SCROLL | SAVE_HISTORY | SAVE_FINANCE | SAVE_DOSSIER | SAVE_GROUPS | SAVE_MOVEMENT | SAVE_SQUADS | SAVE_ROSTER | SAVE_VEHICLE | SAVE_PATROL | SAVE_SCHEDULE
                   | SAVE_CLOCK | SAVE_LAPTOP | SAVE_REVEALED | SAVE_CACHE | SAVE_APPLY | SAVE_REWRITE | SAVE_REPLAY | SAVE_ROOFS | SAVE_RECORD | {"ja2_save_quests_read", "ja2_save_strategic_status_read"}
                   | SAVE_PRESERVED | SAVE_LINKS | SAVE_ORDER | SAVE_PLACEMENT | SAVE_MAP_NESTED | SAVE_WORLD_BOMBS | SAVE_WORLD_STORE | SAVE_WORLD_SLOTS | SAVE_WORLD_MAP | SAVE_POOL_QUERY | SAVE_POOL_ACCESS | SAVE_POOL_VISIBILITY | SAVE_POOL_LOCATOR | SAVE_POOL_GRAPHIC | SAVE_POOL_MOVE | SAVE_POOL_INSERT
                   | SAVE_KNOWLEDGE_WRITERS | SAVE_SECTOR_LIST | SAVE_SECTOR_FLAGS | SAVE_DOORS | {"ja2_save_team_turn_write", "ja2_save_creature_write", "ja2_save_strategic_ai_write", "ja2_save_renewal_write",
                                                             "ja2_save_orders_write", "ja2_save_shipping_write", "ja2_save_civ_quotes_write",
                                                             "ja2_save_renewals_read", "ja2_save_bobby_orders_read", "ja2_save_postal_list_read"},
        "symbols_by_adapter": {"SaveLoadGame.cpp": (SAVE_IO - {"ja2_save_strategic_ai_span_187"}) | SAVE_CANDIDATE | {"ja2_save_world_map_item"} | SAVE_MAP_NESTED,
                               "Game Clock.cpp": SAVE_CLOCK, "laptop.cpp": SAVE_LAPTOP,
                               "ASD.cpp": {"ja2_save_asd_write", "ja2_save_asd_read"},
                               "MilitiaIndividual.cpp": {"ja2_save_individual_militia_write", "ja2_save_militia_record_write", "ja2_save_individual_militia_read", "ja2_save_militia_record_read"},
                               "DynamicDialogue.cpp": {"ja2_save_dynamic_dialogue_write", "ja2_save_dynamic_dialogue_read"},
                               "PMC.cpp": {"ja2_save_pmc_write", "ja2_save_pmc_read"},
                               "CampaignStats.cpp": SAVE_STATS_WRITERS | {"ja2_save_campaign_stats_read", "ja2_save_incident_stats_read"},
                               **{n: {s, SAVE_CAMPAIGN_READERS[n]} for n, s in SAVE_CAMPAIGN_WRITERS.items()
                                  if n not in ("SaveLoadScreen.cpp", "Rebel Command.cpp")},
                               "Game Events.cpp": {"ja2_save_strategic_events_read"},
                               "Rebel Command.cpp": {SAVE_CAMPAIGN_WRITERS["Rebel Command.cpp"], "ja2_save_refresh_missions_read", "ja2_save_rebel_read"},
                               "Soldier Profile.cpp": {SAVE_CAMPAIGN_READERS["Soldier Profile.cpp"]},
                               "SaveLoadScreen.cpp": SAVE_HEADERS | {SAVE_CAMPAIGN_WRITERS["SaveLoadScreen.cpp"], SAVE_CAMPAIGN_READERS["SaveLoadScreen.cpp"]},
                               "Map Screen Interface.cpp": SAVE_LEAVE,
                               "Map Screen Interface Map Inventory.cpp": SAVE_INVENTORY,
                               "BufferMan.cpp": SAVE_BUFFER, "message.cpp": SAVE_MESSAGES | {"ja2_save_map_messages_read"},
                               "Map Screen Interface Bottom.cpp": SAVE_SCROLL,
                               "history.cpp": SAVE_HISTORY, "finances.cpp": SAVE_FINANCE,
                               "files.cpp": SAVE_DOSSIER, "Strategic Movement.cpp": SAVE_GROUPS | SAVE_MOVEMENT,
                               "Squads.cpp": SAVE_SQUADS | SAVE_ROSTER, "Vehicles.cpp": SAVE_VEHICLE | {SAVE_CAMPAIGN_READERS["Vehicles.cpp"]},
                               "MilitiaSquads.cpp": SAVE_PATROL,
                               "Scheduling.cpp": SAVE_SCHEDULE,
                               "Keys.cpp": SAVE_TABLES | SAVE_DOORS | {"ja2_save_keys_read"}, "SmokeEffects.cpp": SAVE_TABLES | SAVE_SMOKE,
                               "Arms Dealer Init.cpp": {"ja2_save_dealer_write"},
                               "bullets.cpp": {"ja2_save_bullet_write"} | {SAVE_COMBAT_READERS["bullets.cpp"]},
                               "Strategic Town Loyalty.cpp": {SAVE_STRATEGIC_READERS["Strategic Town Loyalty.cpp"]},
                               "Interface Items.cpp": SAVE_CURSOR | {SAVE_STRATEGIC_READERS["Interface Items.cpp"]},
                               "Air Raid.cpp": {SAVE_COMBAT_READERS["Air Raid.cpp"]},
                               "physics.cpp": SAVE_PHYSICS | {SAVE_COMBAT_READERS["physics.cpp"]},
                               "Explosion Control.cpp": {"ja2_save_explosion_write"} | {SAVE_COMBAT_READERS["Explosion Control.cpp"]},
                               "TeamTurns.cpp": {"ja2_save_team_turn_write"} | {SAVE_COMBAT_READERS["TeamTurns.cpp"]},
                               "Creature Spreading.cpp": {"ja2_save_creature_write"} | {SAVE_STRATEGIC_READERS["Creature Spreading.cpp"]},
                               "Strategic AI.cpp": {"ja2_save_strategic_ai_write"},
                               "Merc Contract.cpp": {"ja2_save_renewal_write", "ja2_save_renewals_read"},
                               "BobbyRMailOrder.cpp": {"ja2_save_orders_write", "ja2_save_bobby_orders_read"},
                               "PostalService.cpp": {"ja2_save_shipping_write", "ja2_save_postal_list_read"},
                               "LightEffects.cpp": SAVE_TABLES | SAVE_LIGHT | {SAVE_STRATEGIC_READERS["LightEffects.cpp"]},
                               "NPC.cpp": SAVE_NPC,
                               "Civ Quotes.cpp": {"ja2_save_civ_quotes_write"} | {SAVE_STRATEGIC_READERS["Civ Quotes.cpp"]},
                               "Strategic Mines LUA.cpp": SAVE_MINES | {"ja2_save_mine_list_read", "ja2_save_mines_read"},
                               "Quests.cpp": SAVE_KNOWLEDGE_WRITERS | {"ja2_save_knowledge_bytes", "ja2_save_knowledge_bytes_confirm", "ja2_save_quests_read"},
                               "Strategic Status.cpp": {"ja2_save_strategic_status_read"},
                               "strategicmap.cpp": {"ja2_save_strategic_info_read"},
                               "Queen Command.cpp": SAVE_SECTOR_LIST | {"ja2_save_underground_read"},
                               "SaveLoadMap.cpp": SAVE_REVEALED | SAVE_CACHE | SAVE_APPLY | SAVE_RECORD | SAVE_REWRITE | SAVE_REPLAY,
                               "worldman.cpp": SAVE_ROOFS, "Tactical Save.cpp": SAVE_SECTOR_FLAGS,
                               "Soldier Init List.cpp": SAVE_PLACEMENT | SAVE_ORDER | SAVE_LINKS,
                               "Enemy Soldier Save.cpp": SAVE_PRESERVED,
                               "World Items.cpp": SAVE_WORLD_STORE | SAVE_WORLD_BOMBS | SAVE_WORLD_SLOTS | (SAVE_WORLD_MAP - {"ja2_save_world_map_item"}),
                               "Handle Items.cpp": SAVE_POOL_QUERY | SAVE_POOL_ACCESS | SAVE_POOL_VISIBILITY | SAVE_POOL_LOCATOR | SAVE_POOL_GRAPHIC | SAVE_POOL_MOVE | SAVE_POOL_INSERT},
        "common": {"save.nested_bounds": "PASS: nested save counts, cursor queries and retries",
                   "save.map_effects_matrix": "PASS: 1342 map effect checks",
                   "save.legacy_smoke_matrix": "PASS: 7920 legacy smoke checks",
                   "save.campaign_matrix": "PASS: 813 campaign sequences",
                   "save.postload_matrix": "PASS: 1118 postload sequences",
                   "save.input_flow_matrix": "PASS: input flow boundaries, exceptions and followups",
                   "save.header_flow_matrix": "PASS: header flow boundaries, short options and both commit modes",
                   "save.gate_matrix": "PASS: gate order, flags, bounds and team results",
                   "save.prefix_matrix": "PASS: prefix order, verification and residual view",
                   "save.chain_matrix": "PASS: preflight chain order, spans and sector origin",
                   "save.handoff_matrix": "PASS: handoff bounds, cursor, diagnosis, snapshot lifetime and followups",
                   "save.gate_caller": "PASS: gate caller preserves state, frees once and reaches prefix",
                   "save.prefix_caller": "PASS: prefix caller preserves state, frees once and reaches chain",
                   "save.chain_caller": "PASS: chain caller frees once, preserves state and reaches next commit",
                   "save.pool_selection_matrix": "PASS: 2250 early pool selections",
                   "save.entry_matrix": "PASS: 7680 entry sequences",
                   "save.world_matrix": "PASS: 810 world sequences",
                   "save.pilot_matrix": "PASS: 956 pilot sequences",
                   "save.resume_modes": "PASS: resume music, beta, test and debug modes",
                   "save.resume_matrix": "PASS: 1664 resume sequences",
                   "save.reinforce_matrix": "PASS: 2401 reinforce sequences",
                   "save.final_matrix": "PASS: 512 final sequences",
                   "save.file_transfer_matrix": "PASS: 1024 embedded transfer sequences",
                   "save.delivery_matrix": "PASS: 534 delivery sequences",
                   "save.schedule_replace_matrix": "PASS: staged schedule replacement",
                   "save.sections_matrix": "PASS: 368 section sequences",
                   "save.mines_matrix": "PASS: 400 mine sequences",
                   "save.general_matrix": "PASS: 121 general sequences",
                   "save.dealers_matrix": "PASS: 175 dealer sequences",
                   "save.dealer_write_matrix": "PASS: live dealer lists, nested objects and first failure",
                   "save.flight_write_matrix": "PASS: 1050 live flight writes and followups",
                   "save.explosion_write_matrix": "PASS: 2421 explosion writes, live slots and local close",
                   "save.turn_write_matrix": "PASS: 794 team turn and creature writes, live fields and music",
                   "save.strategic_ai_write_matrix": "PASS: 2366 strategic AI writes, live counts and clamp",
                   "save.leave_write_matrix": "PASS: 676 renewal and leave writes, live links and owners",
                   "save.shipping_write_matrix": "PASS: 484 mail orders and shipments, live packages and close",
                   "save.quotes_write_matrix": "PASS: 769 NPC, backup and civilian quote writes, live sources",
                   "save.tables_matrix": "PASS: 704 saved table sequences",
                   "save.scripts_matrix": "PASS: 336 NPC script sequences",
                   "save.quote_replace_matrix": "PASS: NPC quote replacement and retries",
                   "save.npc_matrix": "PASS: 560 NPC quote sequences",
                   "save.quests_matrix": "PASS: 114 quest and opponent sequences",
                   "save.map_temp_write_matrix": "PASS: 259 map transfers, failures, throws and clean follow-ups",
                   "save.map_transfers_matrix": "PASS: 198 map transfer and legacy sequences",
                   "save.mapfiles_matrix": "PASS: 2240 map file sequences",
                   "save.world_item_matrix": "PASS: 132 world item cases and map/sector compatibility",
                   "save.map_corpses_matrix": "PASS: corpse file sequences: 234, throws: 52",
                   "save.map_revealed_matrix": (
                       "mod 0 reveal 0:000000000c00220011000000\n"
                       "mod 1 reveal 1:000000000800110012830000\n"
                       "mod 2 reveal 1:0000000008000000188b0000\n"
                       "mod 3 reveal 1:000000000100000014000000\n"
                       "structure +noswcfDnoswcfnoswcf.noswcf...............NOWCF-NEO+RC[G]- flags 1090519040 reveal 0100\n"
                       "PASS: reveal file sequences: 328, throws: 39"),
                   "save.map_replay_matrix": "PASS: map replay sequences: 708, throws: 71",
                   "save.sector_flow_matrix": "PASS: sector flow sequences: 1111, failures: 23, throws: 48",
                   "save.world_store_matrix": "PASS: world store sequences: 525, throws: 12",
                   "save.world_bombs_matrix": "PASS: world bombs sequences: 3338, throws: 5",
                   "save.world_slots_matrix": "PASS: world slots sequences: 7525, throws: 3, sends: 38",
                   "save.npc_temp_matrix": "PASS: npc temp sequences: 526, throws: 5",
                   "save.world_map_matrix": "PASS: world map sequences: 3080, throws: 9",
                   "save.world_map_load_matrix": "PASS: world map load profiles: 1024",
                   "save.map_nested_matrix": "PASS: nested map readers, rollback, depth and retries",
                   "save.placement_list_matrix": "PASS: soldier placement lists, sound and retries",
                   "save.placement_order_matrix": "PASS: placement order, identity, profiles and list switches",
                   "save.placement_links_matrix": "PASS: placement link transfers, team bounds and partial effects",
                   "save.preserved_count_matrix": "PASS: preserved counts, link effects and removal order",
                   "save.pool_query_matrix": "PASS: pool query sequences: 2048",
                   "save.pool_insert_matrix": "PASS: pool insert profiles: 1024, drops: 6",
                   "save.pool_move_matrix": ("split 3 2 3 GMFWAMAMGMFSIWAM\n"
                                             "same 1 2 3 GMFWAM\n"
                                             "partial 0 W 2 GMFWAMGMFW 4352 17408 17408 5\n"
                                             "partial 0 A 2 GMFWAMGMFWA 4352 17408 17408 7\n"
                                             "partial 0 W 3 GMFWAMGMFWAMGMFSIW 256 1024 17408 3\n"
                                             "partial 1 W 2 GMFWAMGMFW 4352 17408 17408 5\n"
                                             "partial 1 A 2 GMFWAMGMFWA 4352 17408 17408 7\n"
                                             "partial 1 W 3 GMFWAMGMFWAMGMFSIW 256 1024 17408 3\n"
                                             "fault G GMFDWG 1\nfault M GMFDWGM 1\nfault F GMFDWGMF 1\n"
                                             "fault C GMFDWGMFC 1\nfault S GMFDWGMFCS 1\n"
                                             "fault I GMFDWGMFCSI 1\nfault W GMFDWGMFCSIDW 12\n"
                                             "fault A GMFDWGMFCSIDWA 12\nPASS: pool move sequences: 2048"),
                   "save.pool_graphic_matrix": ("fault T TF 0 0\nfault A TAF 0 0\nfault B TBF 0 0\n"
                                                "fault R RF 2 1024\nfault S SF 2 1024\n"
                                                "fault M TAMF 2 1024\nfault F RMFF 2 1024\n"
                                                "PASS: pool graphic sequences: 2048"),
                   "save.pool_locator_matrix": "PASS: pool locator sequences: 2048",
                   "save.pool_visibility_matrix": "PASS: pool visibility sequences: 2048",
                   "save.pool_access_matrix": "PASS: pool access sequences: 2048",
                   "save.sector_transfer_matrix": "PASS: sector transfer sequences: 864, throws: 9",
                   "save.map_rewrite_matrix": "PASS: map rewrite sequences: 530, throws: 37",
                   "save.map_record_matrix": "PASS: map record sequences: 752, throws: 111",
                   "save.map_apply_matrix": "PASS: map apply sequences: 4662, throws: 18",
                   "save.map_cache_matrix": "PASS: modified map cache sequences: 86, throws: 16",
                   "save.map_doors_matrix": "PASS: door table and status sequences: 137",
                   "save.map_items_matrix": "PASS: sector item files and partial adoption",
                   "save.inventory_writer": "PASS: Schreibfolge, VFS und Datei (5061 Prüfungen)",
                   "save.inventory_pool_wire": "PASS: 109 inventory lengths, 108 short files",
                   "save.pool_span_matrix": "PASS: IPQ snapshots",
                   "save.inventory_pool_matrix": "PASS: Inventarpool und VFS (12959 Prüfungen)",
                   "save.inventory_pool_bounds": "PASS: 14 pool cases and 40 slot counts",
                   "save.inventory_pool_lbe": "PASS: IPQ LBE rollback on 4 late failures and successful retry",
                   "save.inventory_pool_first_modern": "PASS: version 102, 26 bytes rejected before header, 27 accepted",
                   "save.inventory_pool_legacy": "PASS: 3 inventory files with version 101",
                   "save.input_matrix": "input: 36 cases verified",
                   "save.merc_writers": "PASS: merc profiles, soldiers, paths, live data, failures, throws and followups",
                   "save.load_combat": "PASS: 332 combat reads, exceptions and retries",
                   "save.load_delivery": "PASS: delivery reader failures and retries",
                   "save.load_paths": "PASS: 1387 path reads, failures and retries",
                   "save.load_groups": "PASS: 146 group reads, failures and retries",
                   "save.load_strategic": "PASS: 171 strategic reads, exceptions and retries",
                   "save.load_campaign": "PASS: 285 campaign reads, partial states, throws and followups",
                   "save.load_blocks": "PASS: 364 block reads, partial transfers, throws and followups",
                   "save.input_return": "input: short header returned and released",
                   "save.input_preflight": "input: invalid game options preserve current state",
                   "save.input_commit": "input: destructive state starts after valid game options",
                   "save.input_semantic": "input: 4 semantic preflight cases",
                   "save.input_fade_pause": "input: 458752 fade-in pause decisions",
                   "save.input_route": "input: 61440 retry and failure routes",
                   "save.input_completion": "save: 6966 completion highlights and messages",
                   "save.input_load_slot": "input: 68608 load slot decisions and paths",
                   "save.input_option_source": "input: 13056 option sources",
                   "save.input_option_commit": "input: options committed at 101/102 and 119/120; short block rejected before retry",
                   "save.inventory_init": "PASS: inventory mode after map, four effects, exceptions and screen ID",
                   "save.tactical_clock": "PASS: tactical flags, clock buffer over return value, entry exception and followup",
                   "save.save_pause": "PASS: late pause screens, noncanonical flags, exceptions and clean followup",
                   "save.save_return": "PASS: failed save close, pause, message, space and clean followup",
                   "save.header_sector": "PASS: late world, squad, both team passes and clean followup",
                   "save.description": "PASS: quick description, late fallback, caller capacity and clean followup",
                   "save.header_state": "PASS: header clock, network, late world, single draw and clean followup",
                   "save.save_entry": "PASS: signed save gate, pause, popup, late screen and clean followup",
                   "save.load_return": "PASS: load return, exit dialog, single pool callback and clean followup",
                   "save.section_final": "PASS: strategic, delivery, campaign and final groups through repairs",
                   "save.key_mines": "PASS: keys, quotes, random, smoke, dealers, general and mines through loyalty progress",
                   "save.quest_npc": "PASS: quests, Lua, opponents, messages and NPCs through key table progress",
                   "save.group_maps": "PASS: underground, fortifications, squads, groups and maps through quest progress",
                   "save.soldier_mail": "PASS: soldiers, transfers, mail and strategy through underground progress",
                   "save.event_prefix": "PASS: event and laptop failures, progress through profiles and followup",
                   "save.input_fixed_span": "input: 65545 tactical and clock spans",
                   "save.input_tactical_span": "input: tactical status spans verified without global effects",
                   "save.input_tactical_reject": "input: tactical status rejection preserves current state",
                   "save.input_tactical_team_reject": "input: tactical team rejection preserves current state",
                   "save.input_event_span": "input: 4282 strategic event spans",
                   "save.input_event_preflight": "input: short event count and queue rejected before teardown; real reader consumes complete queue",
                   "save.input_laptop_preflight": "input: absent laptop and four short blocks rejected before teardown; four exact prefixes accepted",
                   "save.input_tactical_short": "input: tactical status truncation rejected at versions 109 and 110",
                   "save.input_tactical_entry": "input: tactical status reader keeps validated bounds after teardown",
                   "save.input_clock_short": "input: game clock truncation rejected at versions 109 and 110",
                   "save.input_clock_entry": "input: game clock reader consumes the validated 62-byte span after teardown",
                   "save.input_slot": "input: negative slots rejected before state access",
                   "save.tactical_team_matrix": "save tactical teams: 4102 cases",
                   "save.movement_matrix": "PASS: 17287 movement checks digest=0xd4211334df56bb02",
                   "save.squads_matrix": "PASS: 26704 squads checks digest=0xbf964860ab7bd956",
                   "save.roster_matrix": "PASS: 37865 roster checks digest=0x14e9afca7239fcd4",
                   "save.vehicle_matrix": "PASS: 29438 vehicle checks digest=0xfee7666ebe1a197f",
                   "save.patrol_matrix": "PASS: 7246 patrol checks digest=0x88b293254a756a36",
                   "save.schedule_matrix": "PASS: 72480 schedule checks digest=0x7acb1b3bd39b628c",
                   "save.schedule_write_matrix": "PASS: 2688 schedule writes, live links and versions",
                   "save.vehicle_write_matrix": "PASS: 812 vehicle writes, live seats, paths and groups",
                   "save.asd_militia_write_matrix": "PASS: 6801 division writes, fixed helicopter count and live militia iterators",
                   "save.rebel_write_matrix": "PASS: 5120 rebel writes, live bytes and status only",
                   "save.general_write_matrix": "PASS: 7168 general writes, hidden flags and local close",
                   "save.mines_write_matrix": "PASS: 5771 mines cases, live tables and length only",
                   "save.patrol_write_matrix": "PASS: 9684 patrol cases, live links and late IDs",
                   "save.movement_write_matrix": "PASS: 1524 movement cases, live lists and subsection failures",
                   "save.sector_write_matrix": "PASS: 5204 sector cases, live head and links",
                   "save.knowledge_write_matrix": "PASS: 240 knowledge cases, live facts and separate Lua",
                   "save.opponent_write_matrix": "PASS: 640 common opponent cases, 64 additional on Rust builds, live byte prefixes",
                   "save.message_write_matrix": "PASS: 2592 message cases per build, 256 slots, live headers and late metadata",
                   "save.embedded_write_matrix": "PASS: 146 common embedded cases, 16 additional on Rust builds, source ownership and checked steps",
                   "save.history_write_matrix": "PASS: 2962 history writes, live markers and fixed counts",
                   "save.stats_write_matrix": "PASS: 1921 stats writes, live history and current incident",
                   "save.campaign_tables_matrix": "PASS: 800 campaign table writes, live sources and mission bytes",
                   "save.cursor_write_matrix": "PASS: 1600 cursor writes, live object and status",
                   "save.sector_matrix": "PASS: 1744092 sector checks digest=0xd6dc6d94cce6ffbb",
                   "save.groups_matrix": "PASS: 18557 groups checks digest=0x2cc539d743d37b06",
                   "save.dossier_matrix": "PASS: 233603 dossier checks digest=0x43a5364519aec41f",
                   "save.posting_matrix": "PASS: 11375 posting checks digest=0xebf9c53a994544e1",
                   "save.finance_matrix": "PASS: 2746 finance checks digest=0x64a970c3774ca775",
                   "save.pages_matrix": "PASS: 10131 pages checks digest=0x2ef3f600729d171f",
                   "save.ledger_matrix": "PASS: 6040 ledger checks digest=0x129acea648380111",
                   "save.display_matrix": "PASS: 79989 display checks digest=0x2e72d955d3ea3fed",
                   "save.scroll_matrix": "PASS: 36040 scroll checks digest=0xb38dda4944fc0d02",
                   "save.tone_matrix": "PASS: 4153 tone checks digest=0x3d805e877347ba15",
                   "save.route_matrix": "PASS: 10273 route checks digest=0xa95ff30e2018c536",
                   "save.message_written": "PASS: 57640 written checks digest=0x7be295f5eb4777d6",
                   "save.message_matrix": "PASS: 203602 msg checks digest=0x41106845de2e1e07",
                   "save.mail_matrix": "PASS: 364 mail checks digest=0xdca19874e3160807",
                   "save.buffer_matrix": "PASS: 33463 buffer checks digest=0x8411b60ef5787b50",
                   "save.restore_matrix": "PASS: restore backend failures and retries",
                   "save.embedded_matrix": "PASS: 684 embedded checks",
                   "save.soldier_body_matrix": "PASS: soldier bodies before teardown",
                   "save.soldier_target_matrix": "PASS: soldier targets before teardown",
                   "save.soldier_span_matrix": "PASS: soldier table boundaries before teardown",
                   "save.file_mail_span_matrix": "PASS: file and mail boundaries before teardown",
                   "save.strategic_span_matrix": "PASS: strategic boundaries before teardown",
                   "save.map_knowledge_matrix": "PASS: map knowledge boundaries before teardown",
                   "save.dialogue_matrix": "PASS: dialogue boundaries before teardown",
                   "save.dealer_replace_matrix": "PASS: dealer stock and bag replacements",
                   "save.dealer_span_matrix": "PASS: dealer span boundaries before teardown",
                   "save.general_span_matrix": "PASS: general span boundaries before teardown",
                   "save.object_shell_matrix": "PASS: object shells and retries",
                   "save.physics_replace_matrix": "PASS: physics slot and bag replacements",
                   "save.flight_span_matrix": "PASS: flight span boundaries before teardown",
                   "save.turn_span_matrix": "PASS: turn span boundaries before teardown",
                   "save.explosion_span_matrix": "PASS: explosion span boundaries before teardown",
                   "save.garrison_links_matrix": "PASS: surface sectors and garrison links",
                   "save.ai_allocation_matrix": "PASS: strategic AI allocation boundaries",
                   "save.strategic_ai_span_matrix": "PASS: strategic AI span boundaries before teardown",
                   "save.cursor_replace_matrix": "PASS: cursor source and bag replacements",
                   "save.cursor_span_matrix": "PASS: cursor span boundaries before teardown",
                   "save.backup_span_matrix": "PASS: backup span boundaries before teardown",
                   "save.leave_replace_matrix": "PASS: leave list and bag replacements",
                   "save.delivery_commit_matrix": "PASS: staged delivery tables",
                   "save.renewal_commit_matrix": "PASS: staged vehicle groups and renewals",
                   "save.delivery_span_matrix": "PASS: delivery span boundaries before teardown",
                   "save.postal_span_matrix": "PASS: postal span boundaries before teardown",
                   "save.campaign_span_matrix": "PASS: campaign span boundaries before teardown",
                   "save.history_span_matrix": "PASS: history span boundaries before teardown",
                   "save.division_span_matrix": "PASS: division span boundaries before teardown",
                   "save.militia_span_matrix": "PASS: militia span boundaries before teardown",
                   "save.rebel_events_matrix": "PASS: mission events before teardown",
                   "save.rebel_span_matrix": "PASS: rebel span boundaries before teardown",
                   "save.soldier_paths_matrix": "PASS: soldier path recipients and retries",
                   "save.soldiers_matrix": "PASS: 11059 soldier checks",
                   "save.profile_items_matrix": "PASS: 44 profile inventory sequences",
                   "save.profile_items_short": "PASS: 59 short profile inventories and clean follow-ups",
                   "save.profile_checksum_matrix": "PASS: profile checksums before teardown",
                   "save.profile_bounds": "PASS: profile bounds through version 187",
                   "save.opinions_matrix": "PASS: 32 profile opinion sequences",
                   "save.opinions_legacy": "PASS: 38 legacy opinion sequences",
                   "save.profiles_matrix": "PASS: 8700 profile checks",
                   "save.header_route_matrix": "PASS: 7338 header route checks",
                   "save.quick_load_matrix": "PASS: 7267 quick load checks",
                   "save.hint_matrix": "PASS: 20581 hint checks digest=0xd9c78085ad75cf67",
                   "save.shortcut_matrix": "PASS: 1036010 shortcut checks digest=0xb9e01aa7c9451379",
                   "save.selection_matrix": "PASS: 61622 selection checks digest=0x66538d039e93f9dc",
                   "save.layout_matrix": "PASS: 149555 layout checks digest=0xb023280634dd2a97",
                   "save.turn_matrix": "PASS: 4781 turn checks digest=0x4c100eec272e09fd",
                   "save.navigation_matrix": "PASS: 240005 navigation checks digest=0xb5321d1a82fd20e9",
                   "save.read_header_matrix": "PASS: read header sequence, exception and followup",
                   "save.pool_capture_exceptions": "PASS: capture allocation scope and close precedence with followup",
                   "save.pool_capture_matrix": (
                       'size=0 fault=0 step=0 ok=0 selected=0 bytes=0 read=0 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=1 step=0 ok=1 selected=1 bytes=0 read=0 close=0 exception=0\n'
                       'size=13782 fault=2 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=3 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=4 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=5 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=1\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=7 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=6 step=0 ok=0 selected=0 bytes=13782 read=1 close=1 exception=2\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=16384 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=16384 fault=1 step=0 ok=1 selected=1 bytes=0 read=0 close=0 exception=0\n'
                       'size=16384 fault=2 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=16384 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=16384 fault=3 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=16384 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=16384 fault=4 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=16384 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=16384 fault=5 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=1\n'
                       'size=16384 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=16384 fault=7 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=16384 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=16384 fault=6 step=0 ok=0 selected=0 bytes=16384 read=1 close=1 exception=2\n'
                       'size=16384 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=1 step=0 ok=1 selected=1 bytes=0 read=0 close=0 exception=0\n'
                       'size=16385 fault=2 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=2 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=3 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=3 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=4 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=4 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=5 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=1\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=5 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=1\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=7 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=7 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=0\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=16385 fault=6 step=0 ok=0 selected=0 bytes=16385 read=2 close=1 exception=2\n'
                       'size=16385 fault=0 step=0 ok=1 selected=1 bytes=13782 read=2 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=1 step=0 ok=1 selected=1 bytes=0 read=0 close=0 exception=0\n'
                       'size=32769 fault=2 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=2 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=2 step=3 ok=0 selected=0 bytes=32768 read=3 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=3 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=3 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=3 step=3 ok=0 selected=0 bytes=32768 read=3 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=4 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=4 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=4 step=3 ok=0 selected=0 bytes=32768 read=3 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=5 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=1\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=5 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=1\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=5 step=3 ok=0 selected=0 bytes=32768 read=3 close=1 exception=1\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=7 step=1 ok=0 selected=0 bytes=0 read=1 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=7 step=2 ok=0 selected=0 bytes=16384 read=2 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=7 step=3 ok=0 selected=0 bytes=32768 read=3 close=1 exception=0\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=32769 fault=6 step=0 ok=0 selected=0 bytes=32769 read=3 close=1 exception=2\n'
                       'size=32769 fault=0 step=0 ok=1 selected=1 bytes=13782 read=3 close=1 exception=0\n'
                       'size=13782 fault=8 step=0 ok=0 selected=0 bytes=0 read=0 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=9 step=0 ok=0 selected=0 bytes=0 read=0 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=10 step=0 ok=1 selected=0 bytes=0 read=0 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=11 step=0 ok=1 selected=0 bytes=0 read=0 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'size=13782 fault=12 step=0 ok=0 selected=0 bytes=0 read=0 close=1 exception=0\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'alias position=0 selected=1 remaining-position=13782\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'alias position=1 selected=0 remaining-position=1\n'
                       'size=13782 fault=0 step=0 ok=1 selected=1 bytes=13782 read=1 close=1 exception=0\n'
                       'PASS: capture block matrix and held consumption\n'
                   ).rstrip("\n"),
                   "save.scan_matrix": "PASS: indexless scan boundaries and followup",
                   "save.header_matrix": "PASS: 8994 header checks digest=0xbe4077c335c101d2"},
        "dispatch": {"save.campaign_dispatch": "PASS: campaign confirmations, 165 stops and clean follow-ups",
                     "save.postload_dispatch": "PASS: postload confirmations, persistent rejection and clean follow-ups",
                     "save.input_flow_dispatch": "PASS: input flow retries, stops and clean followups",
                     "save.header_flow_dispatch": "PASS: header flow retries, stops and clean followups",
                     "save.gate_dispatch": "PASS: bounded gate decisions and clean followups",
                     "save.prefix_dispatch": "PASS: bounded prefix decisions and clean followups",
                     "save.chain_dispatch": "PASS: bounded chain decisions and clean followups",
                     "save.gate_effects": "PASS: gate caller preserves state, frees once and reaches prefix",
                     "save.prefix_effects": "PASS: prefix caller preserves state, frees once and reaches chain",
                     "save.chain_effects": "PASS: chain caller frees once, preserves state and reaches next commit",
                     "save.pool_route_effects": "PASS: pool route confirmed before teardown, single selection and clean followup",
                     "save.teardown_effects": "PASS: teardown confirmed before first effect, bounded retry and clean followup",
                     "save.inventory_init_effects": "PASS: inventory plans confirmed before teardown, retries and clean followup",
                     "save.tactical_clock_effects": "PASS: tactical clock plan retries before teardown, entry failure and clean followup",
                     "save.writer_tail_effects": "PASS: writer tail retries and rejection before effects with clean followup",
                     "save.writer_campaign_effects": "PASS: writer campaign retries and rejection before effects with clean followup",
                     "save.writer_postal_effects": "PASS: writer postal retries and rejection before effects with clean followup",
                     "save.writer_combat_effects": "PASS: writer combat retries and rejection before effects with clean followup",
                     "save.writer_militia_effects": "PASS: writer militia retries and rejection before effects with clean followup",
                     "save.writer_quest_effects": "PASS: writer quest retries and rejection before effects with clean followup",
                     "save.writer_laptop_effects": "PASS: writer laptop retries and rejection before effects with clean followup",
                     "save.writer_prefix_effects": "PASS: writer prefix retries and rejection before effects with clean followup",
                     "save.writer_fixed_effects": "PASS: writer fixed retries and rejection before effects with clean followup",
                     "save.writer_tables_effects": "PASS: writer tables retries and rejection before effects with clean followup",
                     "save.save_pause_effects": "PASS: confirmed pause exclusions reject corruption before effects",
                     "save.save_return_effects": "PASS: save return retries before alreadySaving and clean followup",
                     "save.header_sector_effects": "PASS: header sector retries before alreadySaving and clean followup",
                     "save.description_effects": "PASS: description retries before alreadySaving and clean followup",
                     "save.header_state_effects": "PASS: header plan retries before alreadySaving and clean followup",
                     "save.save_entry_effects": "PASS: save entry retries before alreadySaving and clean followup",
                     "save.load_return_effects": "PASS: load return plan retries before teardown and clean followup",
                     "save.section_final_effects": "PASS: section final plan retries before teardown and clean followup",
                     "save.key_mines_effects": "PASS: key mines plan retries before teardown and clean followup",
                     "save.quest_npc_effects": "PASS: quest NPC plan retries before teardown and clean followup",
                     "save.group_maps_effects": "PASS: group maps plan retries before teardown and clean followup",
                     "save.soldier_mail_effects": "PASS: soldier mail plan retries before teardown and clean followup",
                     "save.event_prefix_effects": "PASS: event prefix retries before teardown and clean followup",
                     "save.handoff_effects": "PASS: handoff caller preserves state, frees once and reaches teardown",
                     "save.pool_selection_dispatch": "PASS: bounded pool selection retries and clean followups",
                     "save.entry_dispatch": "PASS: entry confirmations, persistent rejection and clean follow-ups",
                     "save.world_dispatch": "PASS: world confirmations, persistent rejection and clean follow-ups",
                     "save.pilot_dispatch": "PASS: pilot confirmations, persistent rejection and clean follow-ups",
                     "save.resume_modes_dispatch": "PASS: resume confirmations, persistent rejection and clean follow-ups",
                     "save.resume_dispatch": "PASS: resume confirmations, persistent rejection and clean follow-ups",
                     "save.reinforce_dispatch": "PASS: reinforce confirmations, persistent rejection and clean follow-ups",
                     "save.final_dispatch": "PASS: final confirmations, 90 stops and clean follow-ups",
                     "save.file_transfer_dispatch": "PASS: transfer substitutions and clean retries",
                     "save.delivery_dispatch": "PASS: delivery substitutions and clean follow-ups",
                     "save.schedule_replace_dispatch": "PASS: schedule replacement substitutions",
                     "save.sections_dispatch": "PASS: section substitutions and clean follow-ups",
                     "save.mines_dispatch": "PASS: mine substitutions and clean follow-ups",
                     "save.general_dispatch": "PASS: general confirmations, persistent failures and clean follow-ups",
                     "save.dealers_dispatch": "PASS: dealer substitutions and clean follow-ups",
                     "save.tables_dispatch": "PASS: 4224 table sequences, 126 rejections with clean follow-ups",
                     "save.scripts_dispatch": "PASS: 160 script substitutions and clean follow-ups",
                     "save.quote_replace_dispatch": "PASS: NPC replacement retries and late rejections",
                     "save.npc_dispatch": "PASS: NPC plan retries and early rejections",
                     "save.quests_dispatch": "PASS: knowledge field retries, rejections and clean follow-ups",
                     "save.mapfiles_dispatch": "PASS: confirmed map file retries, rejections and clean follow-ups",
                     "save.world_item_dispatch": "PASS: 93 world item encodes and 7 decodes",
                     "save.inventory_writer_dispatch": "PASS: writer dispatch, mutation rejected and healthy retry",
                     "save.inventory_pool_wire_dispatch": "PASS: pool pages 218/110, counts 981/153, 7 size conversions",
                     "save.pool_span_dispatch": "PASS: IPQ substitutions and retries",
                     "save.inventory_pool_dispatch": "PASS: 21 inventory slot counts and 54 pool plans",
                     "save.candidate_owner_content": "candidate: anonymous main and IPQ, C++ bytes, short write, mutation, sync and close verified",
                     "save.input_dispatch": "input: 33 capacity and 19 length calls",
                     "save.input_effects": "input: 10 rejected substitutions",
                     "save.input_semantic_effects": "input: 35 rejected semantic substitutions",
                     "save.input_fade_pause_effects": "input: eight substituted fade pause decisions and clean follow-ups",
                     "save.input_route_effects": "input: ten substituted retry and dialog decisions; clean follow-up",
                     "save.input_completion_effects": "save: substituted completion used; invalid pairs fall back; quick retry succeeds",
                     "save.input_load_slot_effects": "input: six substituted load slots and four confirmation faults rejected; quick and end-turn retries reach open",
                     "save.input_source_effect": "input: wrong option source rejected before options reader at version 120",
                     "save.input_fixed_effect": "input: crossed tactical spans rejected before validation; retries reach events at 109 and 110",
                     "save.input_event_effects": "input: four substituted event spans stop before teardown and laptop header access",
                     "save.input_laptop_effects": "input: zero rejects before teardown; shifted laptop span falls back with both attachments",
                     "save.tactical_team_effects": "save tactical teams: 4102 cases, 11 transient and 11 persistent faults each",
                     "save.input_team_effects": "input: 7 tactical team attempts before and after teardown",
                     "save.movement_dispatch": "PASS: 119 movement dispatch checks",
                     "save.squads_dispatch": "PASS: 2040 squads dispatch checks",
                     "save.roster_dispatch": "PASS: 35 roster dispatch checks",
                     "save.vehicle_dispatch": "PASS: 86 vehicle dispatch checks",
                     "save.patrol_dispatch": "PASS: 155 patrol dispatch checks",
                     "save.schedule_dispatch": "PASS: 118 schedule dispatch checks",
                     "save.sector_dispatch": "PASS: 33 sector dispatch checks",
                     "save.groups_dispatch": "PASS: 82 groups dispatch checks",
                     "save.dossier_dispatch": "PASS: 280 dossier dispatch checks",
                     "save.posting_dispatch": "PASS: 45 posting dispatch checks",
                     "save.finance_dispatch": "PASS: 37 finance dispatch checks",
                     "save.pages_dispatch": "PASS: 1729 pages dispatch checks",
                     "save.ledger_dispatch": "PASS: 27 ledger dispatch checks",
                     "save.display_dispatch": "PASS: 36 display dispatch checks",
                     "save.scroll_dispatch": "PASS: 382 scroll dispatch checks",
                     "save.route_dispatch": "PASS: 82 route dispatch checks",
                     "save.written_dispatch": "PASS: 193 written dispatch checks",
                     "save.message_dispatch": "PASS: 30 msg dispatch checks",
                     "save.mail_dispatch": "PASS: 21 mail dispatch checks",
                     "save.buffer_dispatch": "PASS: 18 buffer dispatch checks",
                     "save.restore_dispatch": "PASS: restore substitutions and clean retries",
                     "save.embedded_dispatch": "PASS: embedded step substitutions with clean follow-ups",
                     "save.nested_dispatch": "PASS: nested save counts, cursor queries and retries",
                     "save.soldier_body_dispatch": "PASS: soldier body substitutions",
                     "save.soldier_target_dispatch": "PASS: soldier target substitutions",
                     "save.soldier_span_dispatch": "PASS: soldier span substitutions and retries",
                     "save.file_mail_span_dispatch": "PASS: file and mail span substitutions and retries",
                     "save.strategic_span_dispatch": "PASS: strategic span substitutions and retries",
                     "save.map_knowledge_dispatch": "PASS: map knowledge substitutions and retries",
                     "save.dialogue_dispatch": "PASS: dialogue substitutions and retries",
                     "save.dealer_replace_dispatch": "PASS: dealer condition substitutions and retries",
                     "save.dealer_span_dispatch": "PASS: dealer span substitutions and retries",
                     "save.general_span_dispatch": "PASS: general span substitutions and retries",
                     "save.object_shell_dispatch": "PASS: shell substitutions and retries",
                     "save.physics_replace_dispatch": "PASS: physics substitutions and retries",
                     "save.flight_span_dispatch": "PASS: flight span substitutions and retries",
                     "save.turn_span_dispatch": "PASS: turn span substitutions and retries",
                     "save.explosion_span_dispatch": "PASS: explosion span substitutions and retries",
                     "save.garrison_links_dispatch": "PASS: garrison link substitutions and retries",
                     "save.ai_allocation_dispatch": "PASS: strategic AI size substitutions and retries",
                     "save.strategic_ai_span_dispatch": "PASS: strategic AI span substitutions and retries",
                     "save.cursor_replace_dispatch": "PASS: cursor substitutions and retries",
                     "save.cursor_span_dispatch": "PASS: cursor span substitutions and retries",
                     "save.backup_span_dispatch": "PASS: backup span substitutions and retries",
                     "save.leave_replace_dispatch": "PASS: leave field substitutions and retries",
                     "save.delivery_commit_dispatch": "PASS: order size substitutions and retries",
                     "save.renewal_commit_dispatch": "PASS: renewal prefix substitutions and retries",
                     "save.delivery_span_dispatch": "PASS: delivery span substitutions and retries",
                     "save.postal_span_dispatch": "PASS: postal span substitutions and retries",
                     "save.campaign_span_dispatch": "PASS: campaign span substitutions and retries",
                     "save.history_span_dispatch": "PASS: history span substitutions and retries",
                     "save.division_span_dispatch": "PASS: division span substitutions and retries",
                     "save.militia_span_dispatch": "PASS: militia span substitutions and retries",
                     "save.rebel_events_dispatch": "PASS: mission event substitutions and retries",
                     "save.rebel_span_dispatch": "PASS: rebel span substitutions and retries",
                     "save.soldier_paths_dispatch": "PASS: soldier path substitutions and retries",
                     "save.soldiers_dispatch": "PASS: soldier slot and key substitutions with clean follow-ups",
                     "save.profile_items_dispatch": "PASS: profile inventory substitutions and clean follow-ups",
                     "save.profile_checksum_dispatch": "PASS: profile checksum substitutions",
                     "save.profile_bounds_dispatch": "PASS: profile bound substitutions and clean retries",
                     "save.opinions_dispatch": "PASS: opinion substitutions and clean follow-ups",
                     "save.profiles_dispatch": "PASS: profile count and action substitutions with clean follow-ups",
                     "save.header_route_dispatch": "PASS: header route substitutions and clean follow-ups",
                     "save.quick_load_dispatch": "PASS: eight quick load substitutions and clean follow-ups",
                     "save.hint_dispatch": "PASS: 22 hint dispatch checks",
                     "save.shortcut_dispatch": "PASS: 23 shortcut dispatch checks",
                     "save.selection_dispatch": "PASS: 175 selection dispatch checks",
                     "save.layout_dispatch": "PASS: 248 layout dispatch checks",
                     "save.turn_dispatch": "PASS: 315 turn dispatch checks",
                     "save.navigation_dispatch": "PASS: 20 navigation dispatch checks",
                     "save.read_header_dispatch": "PASS: read header sequence, exception and followup",
                     "save.pool_capture_dispatch": "PASS: capture entry, ABI and one-field substitutions with followup",
                     "save.scan_dispatch": "PASS: indexless scan boundaries and followup",
                     "save.header_dispatch": "PASS: 15 header dispatch checks"},
        "scope": "Spielstandnamen, Kopfprüfung, vollständiger Eingabepuffer und dessen Lebensdauer, Lesebereiche, Feldausrichtung, E-Mails, Lesen und Schreiben von Kartenmeldungen und deren Anzeige, Meldungsfilter, Taktikanzeige, Laptop-Datensätze, strategische Gruppenkennungen, Gruppenformat, Trupps, Sektorabfragen, Fahrzeuge, Patrouillenwege, Tagespläne, Sektormarkierungen, Kartendateifolge, Feldbreiten für Quests, Fakten, Lua und Gegnerwissen sowie Umfang und Skriptauffrischungen der NPC-Dialoge.",
        "limit": "Lokalisierung, Formatierung, Dateizugriff und Bildschirmzustand bleiben in C++.",
    },
    "fileman": {
        "switch": "FILEMAN",
        "target": "p710_native_fileman_rules_tests",
        "additional_targets": ("p710_native_fileman_tests",),
        "adapters": ("FileManIO.cpp", "NativeFileMan.cpp"),
        "extra_tests": {"native_fileman_metadata_tests.cpp": "p710_native_fileman_metadata_tests"},
        "test": "native_fileman_rules_tests.cpp",
        "crate": "ja2_file_ffi",
        "exclusive_header": "ja2_file",
        "symbols": FILE_IO | FILE_PATHS,
        "symbols_by_adapter": {"FileManIO.cpp": FILE_IO, "NativeFileMan.cpp": FILE_PATHS},
        "common": {"fileman.paths": "PASS: 228 path checks digest=0xd970482010f7dfd9",
                   "fileman.search": "PASS: 81 search checks digest=0x19c0fddadfbfea06",
                   "fileman.query_cycle": "PASS: 96 query cycle checks digest=0x70f127d7787b49e1",
                   "fileman.open_cycle": "PASS: 25 open cycle checks digest=0x12448168817a0022",
                   "fileman.cycle": "PASS: 800 cycle checks digest=0x4c5a15f5e9c310e5",
                   "fileman.lifetime": "PASS: 214 lifetime checks digest=0xc6578cf83cb37b62",
                   "fileman.rule_matrix": "PASS: 28424 FileMan rule checks digest=0x229a9f51a9d1fd1f",
                   "fileman.handle_contracts": "PASS: 150 FileMan checks; 64-bit native contexts, 32-bit opaque IDs"},
        "dispatch": {"fileman.paths_dispatch": "PASS: 22 path dispatch checks",
                     "fileman.lifetime_dispatch": "PASS: 27 registry dispatch checks",
                     "fileman.rule_dispatch": "PASS: 17 FileMan dispatch checks"},
        "scope": "FileMan-Zugriff, Profilwahl, Übertragung, Positionierung, Größen, Dateiende und Kennungstabelle.",
        "limit": "Puffer, Sperren, VFS, Backend-Aufrufe und Ausnahmen bleiben in C++.",
    },
    "audio": {
        "switch": "AUDIO",
        "target": "p710_native_mixer_tests",
        "additional_targets": ("p710_native_sound_tests", "p710_audio_decoder", "p710_movies",
                               "p710_engine_Utils", "p710_engine_TileEngine"),
        "adapters": ("NativeSoundMan.cpp", "NativeButtonSounds.cpp", "NativeAudioDecoder.cpp", "NativeVideoDecoder.cpp",
                     "Music Control.cpp", "Sound Control.cpp", "Ambient Control.cpp", "environment.cpp"),
        "engine_targets": {"NativeVideoDecoder.cpp": "p710_movies", "Music Control.cpp": "p710_engine_Utils",
                           "Sound Control.cpp": "p710_engine_Utils", "Ambient Control.cpp": "p710_engine_TileEngine",
                           "environment.cpp": "p710_engine_TileEngine"},
        "extra_tests": {"native_ambient_tests.cpp": "p710_native_ambient_tests",
                        "native_position_tests.cpp": "p710_native_position_tests",
                        "native_level_tests.cpp": "p710_native_level_tests",
                        "native_music_tests.cpp": "p710_native_music_tests",
                        "native_button_sound_tests.cpp": "p710_native_button_sound_tests",
                        "native_media_tests.cpp": "p710_native_media_tests",
                        "native_decode_tests.cpp": "p710_native_decode_tests",
                        "native_movie_decisions_tests.cpp": "p710_native_movie_decisions_tests"},
        "test": "native_mixer_tests.cpp",
        "crate": "ja2_audio_ffi",
        "exclusive_header": "ja2_audio",
        "symbols": AUDIO_ENGINE | AUDIO_BUTTONS | AUDIO_MEDIA | AUDIO_MOVIE | AUDIO_DECODE | AUDIO_AMBIENT |
                   {"ja2_audio_music", "ja2_audio_catalog", "ja2_audio_gain", "ja2_audio_space",
                    "ja2_audio_slots", "ja2_audio_emitter"},
        "symbols_by_adapter": {"NativeSoundMan.cpp": AUDIO_ENGINE, "NativeButtonSounds.cpp": AUDIO_BUTTONS,
                               "NativeAudioDecoder.cpp": AUDIO_MEDIA | AUDIO_DECODE,
                               "NativeVideoDecoder.cpp": AUDIO_MEDIA | AUDIO_MOVIE,
                               "Music Control.cpp": {"ja2_audio_music", "ja2_audio_catalog"},
                               "Ambient Control.cpp": {"ja2_audio_ambient_file", "ja2_audio_ambient_record"},
                               "environment.cpp": {"ja2_audio_ambient_period"},
                               "Sound Control.cpp": {"ja2_audio_gain", "ja2_audio_space",
                                                     "ja2_audio_slots", "ja2_audio_emitter"}},
        "common": {"audio.ambient_matrix": "PASS: 13010 ambient checks digest=0xd9cb88866447f851",
                   "audio.ambient_errors": "PASS: 584 ambient error checks",
                   "audio.position_matrix": "PASS: 33966 position checks digest=0x180434f3d328ae21",
                   "audio.level_matrix": "PASS: 732668 level checks digest=0x5cd5f3781910b5fb",
                   "audio.playlist_matrix": "PASS: 28464 playlist checks digest=0x63da432fac330dc5",
                   "audio.music_matrix": "PASS: 55503 music checks, 28359 events digest=0xb0658da596306723",
                   "audio.voice_matrix": "PASS: 19982 voice checks digest=0xd3a34fca604007de",
                   "audio.cache_matrix": "PASS: 546 cache checks digest=0x85a35d95df1b8a23",
                   "audio.decode_matrix": "PASS: 54 audio decode matrix checks",
                   "audio.movie_matrix": "PASS: 67 movie decisions matrix checks",
                   "audio.media_matrix": "PASS: 139 media matrix checks",
                   "audio.button_route": "PASS: 401083 button routing checks digest=0x7e3563d3416b041e",
                   "audio.schedule_matrix": "PASS: 175801 schedule checks digest=0x6285afc4635977e0",
                   "audio.refill_matrix": "PASS: 241678 refill checks digest=0xd54fea78367c843a",
                   "audio.channel_matrix": "PASS: 68436 channel checks digest=0x39cdc43b253a1f02",
                   "audio.mixer_matrix": "PASS: 24771 mixer checks digest=0xec807bf153a97e56"},
        "dispatch": {"audio.ambient_abi": "PASS: 38147 ambient ABI checks",
                     "audio.ambient_dispatch": "PASS: 488 ambient dispatch checks",
                     "audio.position_abi": "PASS: 320764 position ABI checks",
                     "audio.position_dispatch": "PASS: 29 position dispatch checks",
                     "audio.level_abi": "PASS: 92070 level ABI checks",
                     "audio.level_dispatch": "PASS: 40 level dispatch checks",
                     "audio.playlist_abi": "PASS: 5610 playlist ABI checks",
                     "audio.playlist_dispatch": "PASS: 6753 playlist dispatch checks",
                     "audio.music_abi": "PASS: 380160 music ABI checks",
                     "audio.music_dispatch": "PASS: 65 music dispatch checks",
                     "audio.voice_abi": "PASS: 50689 voice ABI checks",
                     "audio.voice_dispatch": "PASS: 25 voice dispatch checks",
                     "audio.cache_abi": "PASS: 47142 cache ABI checks",
                     "audio.cache_dispatch": "PASS: 30 cache dispatch checks",
                     "audio.decode_abi": "PASS: 289115 audio decode abi checks",
                     "audio.decode_dispatch": "PASS: 50 audio decode dispatch checks",
                     "audio.movie_abi": "PASS: 1748705 movie decisions abi checks",
                     "audio.movie_dispatch": "PASS: 10 movie decisions dispatch checks",
                     "audio.media_abi": "PASS: 56576 media abi checks",
                     "audio.media_dispatch": "PASS: 162 media dispatch checks",
                     "audio.button_dispatch": "PASS: 6 button routing dispatch checks",
                     "audio.schedule_dispatch": "PASS: 10 schedule dispatch checks",
                     "audio.refill_dispatch": "PASS: 10 refill dispatch checks",
                     "audio.channel_dispatch": "PASS: 6 channel dispatch checks",
                     "audio.mixer_abi": "PASS: 16 mixer ABI checks",
                     "audio.mixer_dispatch": "PASS: 4 mixer dispatch checks"},
        "scope": "Stereomischer, Kanalwahl, Lautstärke, Panorama, räumliche Tonquellen, Titellisten, Musik- und Stimmensteuerung, Audiocache, Speicher- und Zeitregeln, Ringpuffer, Schaltflächenklänge, Leseplanung beider Medienquellen und Entscheidungen beider Decoder.",
        "limit": "SDL, Speicherbesitz, Codec-Aufrufe, Datei- und Speicherzugriffe, Synchronisation und Zufallsquelle bleiben in C++.",
    },
    "input": {
        "switch": "INPUT",
        "target": "p710_native_keyboard_tests",
        "adapters": ("NativeInput.cpp", "NativeMouseSystem.cpp", "NativeButtons.cpp"),
        "extra_tests": {"native_game_mouse_tests.cpp": "p710_native_game_mouse_tests",
                        "native_fast_help_tests.cpp": "p710_native_fast_help_tests",
                        "native_button_image_tests.cpp": "p710_native_button_image_tests",
                        "native_generic_button_tests.cpp": "p710_native_generic_button_tests"},
        "test": "native_keyboard_tests.cpp",
        "crate": "ja2_input_ffi",
        "exclusive_header": "ja2_input",
        "symbols": INPUT_EVENTS | INPUT_POINTER | INPUT_BUTTONS,
        "symbols_by_adapter": {"NativeInput.cpp": INPUT_EVENTS, "NativeMouseSystem.cpp": INPUT_POINTER,
                               "NativeButtons.cpp": INPUT_BUTTONS},
        "common": {"ui.generate_generic_fixtures": "Wrote ten authored generic/default button fixtures",
                   "ui.original_generic_buttons": "PASS: 10855 generic nine-piece/icon/wrapped-font assertions; authored data only",
                   "input.layout_matrix": "PASS: 125007 layout checks digest=0x685fcd2212aaeff1",
                   "input.gui_matrix": "PASS: 108550 GUI checks digest=0xb079072d757e0a2f",
                   "input.confine_sequence": "PASS: 725 confinement checks",
                   "input.coords_sequence": "PASS: 861 coordinate checks",
                   "input.clip_sequence": "PASS: 10064 clip sequence checks",
                   "input.focus_sequence": "PASS: 12983 focus sequence checks",
                   "input.key_sequence": "PASS: 130 key sequence checks",
                   "input.ring_sequence": "PASS: 2636 input ring checks",
                   "input.queue_matrix": "PASS: 292170 queue checks digest=0x5902ef434ef9faac",
                   "rendering.generate_fixtures": "Wrote four synthetic rendering STI fixtures",
                   "ui.fast_help_contracts": "PASS: 3685 actual native fast-help assertions",
                   "input.help_matrix": "PASS: 737 fast help --help-matrix checks; digest=0x46a0bae9d338f5d6",
                   "ui.generate_fixtures": "Wrote seven authored UI fixtures, including inventory-panel buttons",
                   "ui.shared_button_images": "PASS: 591 shared button-image assertions; authored fixtures only",
                   "input.caption_matrix": "PASS: 401615 caption checks digest=0x373b1186f599b571",
                   "input.canvas_matrix": "PASS: 8675 canvas checks digest=0x4f37535bdf3679b6",
                   "input.style_matrix": "PASS: 186 style checks digest=0x75d7ee97df68d959",
                   "input.parts_matrix": "PASS: 341 parts checks digest=0xac0cc777963acf19",
                   "input.flow_matrix": "PASS: 172 flow checks digest=0x9cb2cdb967121d3a",
                   "input.sweep_matrix": (
                       "Native quick button allocation failed: image=0 x=2 y=2 width=8 height=6 priority=31 buttons=400\n"
                       "Native quick button allocation failed: image=0 x=0 y=0 width=8 height=6 priority=31 buttons=400\n"
                       "PASS: 2003 sweep checks digest=0x2ba42ce6b00decd5"),
                   "input.pictures_matrix": "PASS: 2524 picture checks digest=0xa1234bf35cb287f7",
                   "input.decor_matrix": "PASS: 501791 decoration checks digest=0x5aca462f8fc485bd",
                   "input.control_matrix": "PASS: 42002 control checks digest=0xab27139852ccbcfe",
                   "input.repaint_matrix": "PASS: 99852 repaint checks digest=0x81960e7ef29b3bad",
                   "input.registry_matrix": "PASS: 76833 registry checks digest=0x4bb0125a20c212c1",
                   "input.pick_matrix": "PASS: 115 pick checks digest=0x9c509ad6f51aaae",
                   "input.region_matrix": "PASS: 38 region checks digest=0x21804e085e04289d",
                   "input.pointer_matrix": "PASS: 7860 pointer checks digest=0xa27e7c0685ee7e2d",
                   "input.mouse_matrix": "PASS: 73076 mouse checks digest=0x6fb044065ae273ab",
                   "input.keyboard_matrix": "PASS: 4264135 keyboard checks digest=0x8f37fb5ba2dd3367"},
        "dispatch": {"input.layout_abi": "PASS: 5148 layout ABI checks",
                     "input.layout_dispatch": "PASS: 1579 layout dispatch checks",
                     "input.gui_abi": "PASS: 8 GUI ABI checks",
                     "input.gui_dispatch": "PASS: 8 GUI dispatch checks",
                     "input.confine_abi": "PASS: 70180 confinement ABI checks",
                     "input.confine_dispatch": "PASS: 78 confinement dispatch checks",
                     "input.coords_abi": "PASS: 140 coordinate ABI checks",
                     "input.coords_dispatch": "PASS: 134 coordinate dispatch checks",
                     "input.clip_abi": "PASS: 57367 clip --clip-abi checks",
                     "input.clip_dispatch": "PASS: 44 clip --clip-dispatch checks",
                     "input.focus_abi": "PASS: 20741 focus --focus-abi checks",
                     "input.focus_dispatch": "PASS: 8 focus --focus-dispatch checks",
                     "input.queue_abi": "PASS: 592190 queue --queue-abi checks",
                     "input.queue_dispatch": "PASS: 14 queue --queue-dispatch checks",
                     "input.help_abi": "PASS: 365581 fast help --help-abi checks",
                     "input.help_dispatch": "PASS: 29 fast help --help-dispatch checks",
                     "input.caption_abi": "PASS: 1249 caption ABI checks",
                     "input.caption_dispatch": "PASS: 599 caption dispatch checks",
                     "input.canvas_abi": "PASS: 196747 canvas ABI checks",
                     "input.canvas_dispatch": "PASS: 3770 canvas dispatch checks",
                     "input.style_abi": "PASS: 69776 style ABI checks",
                     "input.style_dispatch": (
                         "Native quick button rejected: image=0 x=4 y=5 flags=0 priority=31 images=1\n"
                         "PASS: 55 style dispatch checks"),
                     "input.parts_abi": "PASS: 2343 parts ABI checks",
                     "input.parts_dispatch": "PASS: 31 parts dispatch checks",
                     "input.flow_abi": "PASS: 7080 flow ABI checks",
                     "input.flow_dispatch": "PASS: 7 flow dispatch checks",
                     "input.sweep_abi": "PASS: 1383 sweep ABI checks",
                     "input.sweep_dispatch": (
                         "Native quick button allocation failed: image=0 x=2 y=2 width=8 height=6 priority=31 buttons=0\n"
                         "PASS: 13 sweep dispatch checks"),
                     "input.pictures_abi": "PASS: 2725 picture ABI checks",
                     "input.pictures_dispatch": "PASS: 15 picture dispatch checks",
                     "input.decor_abi": "PASS: 2314 decoration ABI checks",
                     "input.decor_dispatch": "PASS: 1180 decoration dispatch checks",
                     "input.control_abi": "PASS: 1786653 control ABI checks",
                     "input.control_dispatch": "PASS: 10 control dispatch checks",
                     "input.repaint_dispatch": "PASS: 593 repaint dispatch checks",
                     "input.registry_abi": "PASS: 288108 registry ABI checks",
                     "input.registry_dispatch": "PASS: 10 registry dispatch checks",
                     "input.pick_abi": "PASS: 114667 pick ABI checks",
                     "input.pick_dispatch": "PASS: 8 pick dispatch checks",
                     "input.region_abi": "PASS: 568146 region ABI checks",
                     "input.region_dispatch": "PASS: 17 region dispatch checks",
                     "input.pointer_abi": "PASS: 68576 pointer ABI checks",
                     "input.pointer_dispatch": "PASS: 8 pointer dispatch checks",
                     "input.mouse_abi": "PASS: 264 mouse --mouse-abi checks",
                     "input.mouse_dispatch": "PASS: 8 mouse --mouse-dispatch checks",
                     "input.keyboard_abi": "PASS: 1474 keyboard --abi checks",
                     "input.keyboard_dispatch": "PASS: 34 keyboard --dispatch checks"},
        "scope": "Tastenbelegung, Modifikatoren, Wiederholungen, Maustasten, Rad, Fokusverlust, Mausbegrenzung, Registrierung und Änderung von Mausregionen, Cursorvererbung, Hilfeverzögerung, Schaltflächen mit Platzierung, Rahmen, Schattierung, Neuzeichnung, gemeinsam genutzten Bildern, Platzvergabe, aufgeschobener Freigabe, Rückrufreihenfolge, Mausbindung, Textfarben und Zeilenumbruch sowie Warteschlange.",
        "limit": "SDL-Fenster, Ereignispumpe, Uhrabfrage, Übersetzungstabelle, Speicherbereitstellung und UI-Rückrufe bleiben in C++.",
    },
    "ini": {
        "switch": "INI",
        "target": "p710_native_ini_tests",
        "adapters": ("INIReader.cpp", "NativeRuntime.cpp"),
        "extra_tests": {"native_runtime_tests.cpp": "p710_native_runtime_tests"},
        "test": "native_ini_tests.cpp",
        "test_define": "P710_TEST_RUST_INI",
        "core": "ja2-formats",
        "crate": "ja2_ini_ffi",
        "exclusive_header": "ja2_ini",
        "symbols": INI_READER | INI_RUNTIME,
        "symbols_by_adapter": {"INIReader.cpp": INI_READER, "NativeRuntime.cpp": INI_RUNTIME},
        "common": {"configuration.vfs_order": "2960 native mount checks passed",
                   "configuration.native_arguments": "2090 native argument checks passed",
                   "configuration.original_ini": "original INIReader: 85 checks passed"},
        "dispatch": {"configuration.vfs_ffi_contract": "26478 native mount checks passed",
                     "configuration.vfs_rust_dispatch": "39 native mount checks passed",
                     "configuration.arguments_ffi_contract": "158 native argument checks passed",
                     "configuration.arguments_rust_dispatch": "16 native argument checks passed",
                     "configuration.ini_rust_abi": "INI Rust ABI: 6045 checks passed",
                     "configuration.ini_rust_dispatch": "INI Rust dispatch: 4 7 4 4 5 11 13 5 33 5 controls passed"},
        "scope": "Startoptionen, Anzeigemodus, Skalierungsfaktor, VFS-Profilaufbau, virtuelle Namen, INI-Profilreihenfolge, Ergebnisfortschreibung, Wertebereiche, Wahrheitswerte, Override-Pfade, Textgrenzen, Listentrennung und Zahlenlisten.",
        "limit": "Profilquellen, VFS-Objekte, Eigenschaftszugriff, Vektoren und Diagnosen bleiben in C++. Rust nutzt für Zahlenlisten die System-libc.",
    },
    "png": {
        "switch": "PNG",
        "target": "p710_native_png_tests",
        "adapters": ("PngLoader.cpp",),
        "test": "png_loader_tests.cpp",
        "test_define": "P710_TEST_RUST_PNG",
        "core": "ja2-formats",
        "crate": "ja2_png_ffi",
        "exclusive_header": "ja2_png",
        "symbols": {"ja2_png_header", "ja2_png_offsets", "ja2_png_frame"},
        "fixtures": ("png.generate_fixtures",),
        "common": {"png.production_loaders": "PASS: 3005 PNG/JPC production loader checks"},
        "dispatch": {"png.rust_abi": "PASS: 16 PNG/JPC Rust abi checks",
                     "png.rust_dispatch": "PASS: 43 PNG/JPC Rust dispatch checks"},
        "scope": "PNG-Signatur, IHDR, oFFs, indizierte ETRLE-Kodierung und RGB565 für PNG und JPC.",
        "limit": "libpng, Archivzugriff, XML-Überlagerungen, RGBA-Kopie und abweichende Farbmasken bleiben in C++.",
    },
    "raster": {
        "switch": "PCX_TGA",
        "target": "p710_native_resource_tests",
        "adapters": ("NativeRaster.cpp",),
        "enabled_only": ("NativeRaster.cpp",),
        "cpp_callers": RASTER_CALLERS,
        "test": "image_resource_tests.cpp",
        "test_define": "P710_TEST_RUST_PCX_TGA",
        "core": "ja2-formats",
        "crate": "ja2_raster_ffi",
        "exclusive_header": "ja2_raster",
        "symbols": {"ja2_raster_pcx_header", "ja2_raster_pcx_decode",
                    "ja2_raster_tga_header", "ja2_raster_tga_row"},
        "fixtures": ("resources.generate_fixtures",),
        "common": {"resources.image_api":
                   "PASS: 1046 production resource/ownership checks digest=4690944214676645555"},
        "dispatch": {"resources.pcx_tga_rust_abi": "PASS: 25 PCX/TGA Rust ABI checks",
                     "resources.pcx_tga_rust_dispatch": "PASS: 31 PCX/TGA Rust dispatch checks"},
        "scope": "PCX-Kopf, RLE-Prüfung und Dekodierung sowie TGA-Kopf und Zeilenorientierung.",
        "limit": "Dateien, Speicher und Übernahme bleiben in C++. Externe PCX-Puffer verarbeitet C++.",
    },
    "font": {
        "switch": "FONT",
        "separate_object": True,
        "target": "p710_native_font_layout_tests",
        "additional_targets": ("p710_native_font_replacement_tests", "p710_native_winfont_tests"),
        "extra_tests": {"native_fast_help_tests.cpp": "p710_native_fast_help_tests"},
        "adapters": ("NativeFont.cpp", "NativeFontTranslation.cpp", "NativeTooltipText.cpp",
                     "NativeMouseSystem.cpp"),
        "test": "native_font_layout_tests.cpp",
        "test_define": "P710_TEST_RUST_FONT",
        "core": "ja2-formats",
        "crate": "ja2_text_ffi",
        "symbols": {"ja2_text_font_" + op for op in
                    ("build_index", "index", "width", "height", "position", "measure", "validate", "check", "draw", "codes")},
        "symbols_by_adapter": {"NativeFontTranslation.cpp": {"ja2_text_font_english"},
                               "NativeTooltipText.cpp": {"ja2_text_font_help"},
                               "NativeMouseSystem.cpp": {"ja2_text_font_panel", "ja2_text_font_frame",
                                                         "ja2_text_font_restore"}},
        "common": {
            "rendering.generate_fixtures": "Wrote four synthetic rendering STI fixtures",
            "text.original_font_layout": "PASS: 92 native font layout assertions",
            "fonts.original_replacement_selection": "PASS: 159 native bitmap/scalable replacement assertions",
            "ui.fast_help_contracts": "PASS: 3685 actual native fast-help assertions",
            "fonts.original_winfont_tooltips": "PASS: 250 actual FontControl/WinFont bridge assertions",
            "ui.font_panel_matrix": "PASS: 1635 font markup --panel checks; digest=0x68cc8ed6e95fed0e",
            "ui.font_markup_matrix": "PASS: 121605 font markup --markup checks; digest=0xfec44e637b02ec31",
            "text.bitmap_glyph_matrix": "PASS: 403321 font --glyph checks; digest=0x9a73031461f67ab8",
            "text.bitmap_font_matrix": "PASS: 70648 font --matrix checks; digest=0xa15de7b62babaf72",
        },
        "dispatch": {"ui.font_markup_rust_panel_abi": "PASS: 20 font markup --panel_abi checks",
                     "ui.font_markup_rust_panel_dispatch": "PASS: 33 font markup --panel_dispatch checks",
                     "ui.font_markup_rust_abi": "PASS: 19 font markup --abi checks",
                     "ui.font_markup_rust_dispatch": "PASS: 19 font markup --dispatch checks",
                     "text.bitmap_font_rust_glyph_abi": "PASS: 20 font --glyph_abi checks",
                     "text.bitmap_font_rust_glyph_dispatch": "PASS: 33 font --glyph_dispatch checks",
                     "text.bitmap_font_rust_abi": "PASS: 15 font --abi checks",
                     "text.bitmap_font_rust_dispatch": "PASS: 15 font --dispatch checks"},
        "scope": "Zeichentabelle, Index, Maße, Position, Farbcodes, Hilfetexte und Hilfefenster, ETRLE-Prüfung und RGB565-Ausgabe der Bitmapschrift.",
        "limit": "C++ behält Verwaltung, Ersatzschriften, Formatierung, Aliase und Puffer ohne Kapazitätsnachweis.",
    },
    "viewport": {
        "switch": "VIEWPORT",
        "export_prefixes": ("ja2_blt_viewport_", ("ja2_blt_video_dimensions", "ja2_blt_video_regions",
                                                        "ja2_blt_video_refresh"),
                            "ja2_blt_cursor_", "ja2_blt_video_transfer"),
        "target": "p710_native_viewport_tests",
        "adapters": ("SDLPresentation.cpp", "NativeVideo.cpp", "NativeRuntime.cpp"),
        "test": "native_viewport_tests.cpp",
        "extra_tests": {"native_runtime_tests.cpp": "p710_native_runtime_tests",
                        "native_video_region_tests.cpp": "p710_native_video_region_tests",
                        "native_scroll_refresh_tests.cpp": "p710_native_scroll_refresh_tests",
                        "native_cursor_raster_tests.cpp": "p710_native_cursor_raster_tests"},
        "test_define": "P710_TEST_RUST_VIEWPORT",
        "core": "ja2-formats",
        "crate": "ja2_blit_ffi",
        "symbols": {"ja2_blt_viewport_" + op for op in ("fit", "to_logical", "to_window", "contains")},
        "symbols_by_adapter": {"NativeRuntime.cpp": {"ja2_blt_viewport_scaled", "ja2_blt_viewport_layout",
                                                       "ja2_blt_viewport_frame"},
                               "NativeVideo.cpp": {"ja2_blt_video_dimensions", "ja2_blt_video_regions",
                                                    "ja2_blt_video_transfer", "ja2_blt_video_refresh",
                                                    "ja2_blt_cursor_plan", "ja2_blt_cursor_draw"}},
        "common": {"video.screen_geometry": "11485 native screen checks passed",
                   "runtime.original_profile_boundaries": "69 native runtime/profile/translation checks passed",
                   "video.refresh_flow": "PASS: 220 refresh flow checks",
                   "video.frame_transfers": "PASS: 151 frame transfer checks",
                   "video.cursor_raster": "PASS: 26 cursor raster checks digest=0x35a7fc7f37a04daa",
                   "video.dirty_geometry": "PASS: 15613 video region --matrix checks digest=0x3caae30f1d5ff957",
                   "video.viewport_geometry": "PASS: 133939 viewport --matrix checks digest=0xc83af490b1e85b14"},
        "dispatch": {"video.screen_ffi_contract": "596 native screen checks passed",
                     "video.screen_rust_dispatch": "46 native screen checks passed",
                     "video.refresh_ffi_contract": "PASS: 3800 refresh ABI checks",
                     "video.refresh_rust_dispatch": "PASS: 75 refresh dispatch checks",
                     "video.frame_ffi_contract": "PASS: 272 frame ABI checks",
                     "video.frame_rust_dispatch": "PASS: 49 frame dispatch checks",
                     "video.cursor_ffi_contract": "PASS: cursor ABI, 11 atomic rejections and padded output",
                     "video.cursor_rust_dispatch": "PASS: cursor dispatch, four mutations of plan, status and pixels",
                     "video.dirty_ffi_contract": "PASS: 11 video region --abi checks",
                     "video.dirty_rust_dispatch": "PASS: 6 video region --dispatch checks",
                     "video.viewport_ffi_contract": "PASS: 11 viewport --abi checks",
                     "video.viewport_rust_dispatch": "PASS: 8 viewport --dispatch checks"},
        "scope": "Bildschirmauflösung, Skalierung, Spielschleifenbedingung, Bildrechteck, Fenster- und Spielkoordinaten, Videoabmessungen, geänderte Bildbereiche, RGB565-Bildübertragungen, Bildaufbau mit Fehlerrücknahme und Mauszeigerausgabe.",
        "limit": "SDL-Fenster und Eingabeereignisse bleiben in C++. Xvfb prüft die Ablehnung ohne Fenstermanager.",
    },
    "scroll": {
        "switch": "SCROLL",
        "separate_object": True,
        "target": "p710_native_scroll_tests",
        "additional_targets": ("p710_native_background_tests", "p710_native_overlay_scroll_tests",
                               "p710_engine_TileEngine"),
        "adapters": ("native_background.cpp", "NativeScroll.cpp", "Isometric Utils.cpp", "renderworld.cpp"),
        "engine_targets": dict.fromkeys(("Isometric Utils.cpp", "renderworld.cpp"), "p710_engine_TileEngine"),
        "test": "native_scroll_tests.cpp",
        "test_define": "P710_TEST_RUST_SCROLL",
        "core": "ja2-formats",
        "crate": "ja2_blit_ffi",
        "symbols": {"ja2_blt_scroll"},
        "symbols_by_adapter": {
            "Isometric Utils.cpp": {"ja2_blt_scroll_to_screen", "ja2_blt_scroll_to_cell",
                                    "ja2_blt_scroll_sample", "ja2_blt_scroll_map", "ja2_blt_scroll_relative",
                                    "ja2_blt_scroll_absolute", "ja2_blt_scroll_inverse", "ja2_blt_scroll_bounds",
                                    "ja2_blt_scroll_step", "ja2_blt_scroll_index", "ja2_blt_scroll_grid",
                                    "ja2_blt_scroll_distance", "ja2_blt_scroll_turn", "ja2_blt_scroll_turns"},
            "renderworld.cpp": {"ja2_blt_scroll_queue", "ja2_blt_scroll_directions", "ja2_blt_scroll_flags",
                                "ja2_blt_scroll_flow", "ja2_blt_scroll_geometry", "ja2_blt_scroll_dialog",
                                "ja2_blt_scroll_limits", "ja2_blt_scroll_correct", "ja2_blt_scroll_commit"},
            "native_background.cpp": {"ja2_blt_background_size", "ja2_blt_background_valid",
                                      "ja2_blt_background_copy"},
        },
        "common": {
            "rendering.original_background_buffers": "PASS: 246 production background/save-Z/lock checks",
            "video.original_overlay_scroll": "PASS: 131 real dirty/overlay scroll transaction checks",
            "video.original_scroll_geometry": "PASS: 1793 actual native scroll/strip/padded-Z checks",
            "video.grid_geometry": "PASS: 165785 grid --grid checks",
            "video.isometric_coordinates": "PASS: 60146 iso --iso checks",
            "video.camera_limits": "PASS: 46375 camera --camera checks",
            "video.scroll_world_flow": "PASS: 5022 camera --motion checks",
            "video.world_scroll_redraw": "PASS: 36868 world scroll --world-redraw checks",
            "video.world_scroll_matrix": "PASS: 65065 world scroll --world checks",
            "video.scroll_buffer_matrix": "PASS: 22692 background and scroll matrix; digest=0x30ad14b97d933795",
        },
        "dispatch": {"video.scroll_ffi_contract": "PASS: 26 scroll --abi checks",
                     "video.scroll_rust_dispatch": "PASS: 7 scroll --dispatch checks",
                     "video.grid_geometry_abi": "PASS: 31 grid --grid-abi checks",
                     "video.grid_geometry_dispatch": "PASS: 44 grid --grid-dispatch checks",
                     "video.isometric_coordinates_abi": "PASS: 25 iso --iso-abi checks",
                     "video.isometric_coordinates_dispatch": "PASS: 62 iso --iso-dispatch checks",
                     "video.camera_limits_abi": "PASS: 45 camera --camera-abi checks",
                     "video.camera_limits_dispatch": "PASS: 59 camera --camera-dispatch checks",
                     "video.scroll_world_flow_abi": "PASS: 39 camera --motion-abi checks",
                     "video.scroll_world_flow_dispatch": "PASS: 132 camera --motion-dispatch checks",
                     "video.world_scroll_ffi_contract": "PASS: 19 world scroll --world-abi checks",
                     "video.world_scroll_rust_dispatch": "PASS: 9 world scroll --world-dispatch checks"},
        "scope": "Hintergrundpuffer, ganzzahlige Projektion, Maus- und Kartenposition, Rastergrenzen, Abstände, Drehrichtungen, Kamerasteuerung, Sichtgrenzen, Bildverschiebung und Z-Streifen.",
        "limit": "Radarprojektion, Winkelmessung, globale Zustände, Ton, Sperren und Bildausgabe bleiben in C++.",
    },
    "surface": {
        "switch": "SURFACE",
        "target": "p710_native_surface_ops_tests",
        "adapters": ("NativeSurfaceOps.cpp",),
        "enabled_only": ("NativeSurfaceOps.cpp",),
        "additional_targets": ("p710_engine_Utils", "p710_movies"),
        "engine_targets": {"Cinematics.cpp": "p710_engine_Utils", "NativeCinematicsBink.cpp": "p710_movies"},
        "cpp_callers": {"NativeSurface.cpp": ("sgp::surface_ops",
                                             {"Fill", "Copy", "Scale", "ShadowRect", "ShadowImage", "Indexed", "Image"}),
                        "Cinematics.cpp": ("sgp::surface_ops", {"Smk"}),
                        "NativeCinematicsBink.cpp": ("sgp::surface_ops", {"Movie"})},
        "test": "native_surface_ops_tests.cpp",
        "extra_tests": {"native_surface_image_tests.cpp": "p710_native_surface_image_tests",
                        "native_smkblit_tests.cpp": "p710_native_smkblit_tests",
                        "native_binkblit_tests.cpp": "p710_native_binkblit_tests"},
        "fixtures": ("images.generate_fixtures", "resources.generate_fixtures", "png.generate_fixtures"),
        "test_define": "P710_TEST_RUST_SURFACE",
        "core": "ja2-formats",
        "crate": "ja2_blit_ffi",
        "symbols": {"ja2_blt_surface_" + op for op in
                    ("fill", "copy", "scale", "shadow_rect", "shadow_image", "indexed", "image", "smk", "movie")},
        "common": {"rendering.native_binkblit_matrix": "PASS: 178 movie matrix checks",
                   "rendering.native_smkblit_matrix": "PASS: 133 SMK matrix checks",
                   "rendering.native_surface_matrix":
                   "PASS: 136980 surface matrix assertions; digest=0xbc7ce8d83c945d47",
                   "rendering.native_surface_image_matrix":
                   "PASS: 169 surface image matrix assertions; digest=0x58e826d9bb3d4f77"},
        "dispatch": {"rendering.native_binkblit_abi": "PASS: 48 movie abi checks",
                     "rendering.native_binkblit_dispatch": "PASS: 282 movie dispatch checks",
                     "rendering.native_smkblit_abi": "PASS: 39 SMK abi checks",
                     "rendering.native_smkblit_dispatch": "PASS: 21 SMK dispatch checks",
                     "rendering.native_surface_rust_abi": "PASS: 65558 surface ABI assertions",
                     "rendering.native_surface_rust_dispatch": "PASS: 104 surface dispatch assertions",
                     "rendering.native_surface_image_abi": "PASS: 67 surface image ABI assertions",
                     "rendering.native_surface_image_dispatch": "PASS: 345 surface image dispatch assertions"},
        "scope": "Bildkonvertierung, Füllen, Kopieren, Skalieren, zwei Schattenpfade und indizierte Ausgabe, SMK und RGB565-Filme "
                 "auf verwaltete Flächen.",
        "limit": "Speicherbesitz, Sperren, Paletten, globale Clipgrenzen und externe Rohpuffer bleiben in C++.",
    },
    "format": {
        "switch": "NATIVE_FORMAT",
        "target": "p710_native_format_parser_tests",
        "adapters": ("NativeFormat.cpp",),
        "test": "native_format_parser_tests.cpp",
        "test_define": "P710_TEST_RUST_NATIVE_FORMAT",
        "core": "ja2-formats",
        "crate": "ja2_text_ffi",
        "symbols": {"ja2_text_host_format"},
        "common": {"text.native_format_parser_matrix":
                   "PASS: 736 native-format assertions; cases=733 digest=0x77577f9568fc9d1b"},
        "dispatch": {"text.native_format_rust_dispatch":
                     "PASS: 6 native-format dispatch assertions; calls=10"},
        "scope": "Übersetzung der Formatzeichenketten für schmale und breite Zeichen.",
        "limit": "Variadische Argumente, Locale, CRT und Schreiben in die Zielpuffer bleiben in C++.",
    },
    "unicode": {
        "switch": "NATIVE_TEXT",
        "target": "p710_native_text_tests",
        "adapters": ("NativeText.cpp",),
        "test": "native_text_tests.cpp",
        "extra_tests": {"native_fixed_name_tests.cpp": "p710_native_fixed_name_tests"},
        "test_define": "P710_TEST_RUST_NATIVE_TEXT",
        "core": "ja2-formats",
        "crate": "ja2_text_ffi",
        "symbols": {"ja2_text_utf8_to_native_wide", "ja2_text_native_wide_to_utf8",
                    "ja2_text_native_wide_to_utf16le", "ja2_text_utf16le_to_native_wide",
                    "ja2_text_decode_fixed_utf16le_name"},
        "common": {"text.native_unicode_resources":
                   "PASS: 72 native UTF8/resource-text and CRT assertions; digest=0xe4d67d0f8809e7c3, "
                   "utf16=0xe90337f678dafd83",
                   "text.original_fixed_names":
                   "PASS: 17 fixed UTF16LE name and consumer assertions; digest=0x414aa791291cab9"},
        "dispatch": {"text.native_unicode_rust_dispatch":
                     "PASS: 10 native Unicode dispatch assertions; calls=2/2/3/3",
                     "text.fixed_names_rust_dispatch": "PASS: 5 fixed-name dispatch assertions; calls=5"},
        "scope": "UTF-8, native Wide-Zeichen, UTF-16LE für E-Mail, Kartenmeldungen und feste Namensfelder.",
        "limit": "Bei überlappenden Puffern bleibt der C++-Pfad aktiv.",
    },
    "edt": {
        "switch": "ENCRYPTED_TEXT",
        "target": "p710_native_encrypted_text_tests",
        "runtime_target": "p710_native_runtime",
        "adapters": ("NativeEncryptedText.cpp",),
        "test": "native_encrypted_text_tests.cpp",
        "core": "ja2-formats",
        "crate": "ja2_text_ffi",
        "symbols": {"ja2_text_decode_encrypted_utf16le"},
        "common": {"text.legacy_encrypted_utf16":
                   "PASS: 62 encrypted UTF16 text/FileMan assertions; decode_cases=20 digest=0xdf4391af8d8e02fe"},
        "dispatch": {"text.encrypted_utf16_rust_dispatch":
                     "PASS: 10 Rust encrypted-text dispatch assertions"},
        "scope": "EDT-Dekodierung mit 20 Dekodierfällen und fünf synthetischen Dateien im VFS.",
        "limit": "Dateizugriff und Auswahl der Textdatensätze bleiben in C++.",
    },
    "xml": {
        "switch": "XML_TEXT",
        "target": "p710_native_xml_text_tests",
        "adapters": ("XML_SenderNameList.cpp", "XML_History.cpp", "XML_EmailMercAvailable.cpp",
                     "XML_EmailMercLevelUp.cpp", "XML_Email.cpp", "XML_OldAIMArchive.cpp",
                     "XML_IMPVoices.cpp", "XML_CampaignStatsEvents.cpp", "XML_SquadNames.cpp",
                     "XML_BriefingRoom.cpp", "XML_ShippingDestinations.cpp", "XML_Minerals.cpp",
                     "XML_LoadScreenHints.cpp", "Init.cpp", "language.cpp"),
        "engine_targets": {"Init.cpp": "p710_engine_Ja2"},
        "test": "native_xml_text_tests.cpp",
        "test_define": "P710_TEST_RUST_XML_TEXT",
        "core": "ja2-formats",
        "crate": "ja2_text_ffi",
        "symbols": {"ja2_text_xml_start", "ja2_text_xml_data", "ja2_text_xml_end"},
        "symbols_by_adapter": {
            "language.cpp": {"ja2_text_xml_language", "ja2_text_xml_locale"},
            "Init.cpp": {"ja2_text_xml_faces", "ja2_text_xml_archive"},
            "XML_SenderNameList.cpp": {"ja2_text_xml_load", "ja2_text_xml_table_event"},
            "XML_History.cpp": {"ja2_text_xml_load", "ja2_text_xml_table_event"},
            "XML_EmailMercAvailable.cpp": {"ja2_text_xml_load", "ja2_text_xml_pair_event"},
            "XML_EmailMercLevelUp.cpp": {"ja2_text_xml_load", "ja2_text_xml_pair_event"},
            "XML_Minerals.cpp": {"ja2_text_xml_load", "ja2_text_xml_pair_event"},
            "XML_CampaignStatsEvents.cpp": {"ja2_text_xml_load", "ja2_text_xml_record_event"},
            "XML_LoadScreenHints.cpp": {"ja2_text_xml_load", "ja2_text_xml_record_event"},
            "XML_OldAIMArchive.cpp": {"ja2_text_xml_load", "ja2_text_xml_record_event"},
            "XML_IMPVoices.cpp": {"ja2_text_xml_load", "ja2_text_xml_record_event"},
            "XML_Email.cpp": {"ja2_text_xml_load", "ja2_text_xml_list_event"},
            "XML_SquadNames.cpp": {"ja2_text_xml_load", "ja2_text_xml_list_event"},
            "XML_BriefingRoom.cpp": {"ja2_text_xml_load", "ja2_text_xml_map_event",
                                     "ja2_text_xml_start", "ja2_text_xml_data", "ja2_text_xml_end"},
            "XML_ShippingDestinations.cpp": {"ja2_text_xml_load", "ja2_text_xml_map_event"},
        },
        "common": {
            "text.original_xml_language":
                "PASS: 159342 XML text loader assertions; digest=0xf8a5172373bfa603",
            "text.original_xml_post":
                "PASS: 65520 XML text loader assertions; digest=0x35c921dfa6ee8cf2",
            "text.original_xml_resources":
                "PASS: 3889 XML text loader assertions; digest=0x66a3e6fcdc722ed2",
            "text.original_xml_file_matrix":
                "PASS: 881 XML text loader assertions; digest=0x7fd82a3c61892595",
            "text.original_xml_transitions":
                "PASS: 51 XML text loader assertions; digest=0xd0440c14554d7744",
            "text.original_xml_error_paths":
                "PASS: 18 XML text loader assertions; digest=0x5f887f4e8726fa16",
            "text.original_xml_ui_transitions":
                "PASS: 71 XML text loader assertions; digest=0xfbd04e1e797fb5ed",
            "text.original_xml_map_transitions":
                "PASS: 66 XML text loader assertions; digest=0xe18094e259a20747",
            "text.original_xml_pair_tables":
                "PASS: 132 XML text loader assertions; digest=0x4f9f978bc6919751",
            "text.original_xml_map_fields":
                "PASS: 22 XML text loader assertions; digest=0x6cae99fbbe207828",
            "text.original_xml_lists":
                "PASS: 19 XML text loader assertions; digest=0xe08ca238d7ff312f",
            "text.original_xml_record_tables":
                "PASS: 816 XML text loader assertions; digest=0xf2977ce826204d72",
        },
        "dispatch": {
            "text.xml_rust_dispatch":
                "PASS: 86 XML text loader assertions; digest=0x3ae0528c1ce4d247",
            "text.xml_language_ffi_contract":
                "PASS: 1042 XML text loader assertions; digest=0x14650fb0739d0383",
            "text.xml_language_rust_dispatch":
                "PASS: 477 XML text loader assertions; digest=0x14650fb0739d0383",
            "text.xml_post_ffi_contract":
                "PASS: 966 XML text loader assertions; digest=0x14650fb0739d0383",
            "text.xml_post_rust_dispatch":
                "PASS: 29768 XML text loader assertions; digest=0x14650fb0739d0383",
            "text.xml_load_ffi_contract":
                "PASS: 191120 XML text loader assertions; digest=0x59ae04f67eb76fcc",
            "text.xml_load_rust_dispatch":
                "PASS: 11236 XML text loader assertions; digest=0xc0d0bc62541b851b",
            "text.xml_table_ffi_contract":
                "PASS: 47 XML text loader assertions; digest=0x14650fb0739d0383",
            "text.xml_pair_rust_dispatch":
                "PASS: 193 XML text loader assertions; digest=0x2d17f3ff499f57ea",
            "text.xml_pair_ffi_contract":
                "PASS: 106 XML text loader assertions; digest=0x2ccfc7a2aabd19c3",
            "text.xml_ui_rust_dispatch":
                "PASS: 38 XML text loader assertions; digest=0xc2bd2d85ecd999c7",
            "text.xml_map_rust_dispatch":
                "PASS: 42 XML text loader assertions; digest=0xded66d36a0922d83",
            "text.xml_map_ffi_contract":
                "PASS: 36 XML text loader assertions; digest=0xbf09609f3cbb7009",
            "text.xml_map_record_dispatch":
                "PASS: 16 XML text loader assertions; digest=0x3738cbe9356e3000",
            "text.xml_list_ffi_contract":
                "PASS: 36 XML text loader assertions; digest=0x66df5379547fcc5f",
            "text.xml_list_rust_dispatch":
                "PASS: 28 XML text loader assertions; digest=0xeaf9f51949bc5f9c",
            "text.xml_record_ffi_contract":
                "PASS: 55 XML text loader assertions; digest=0xfa45f1e643c5fec6",
            "text.xml_record_rust_dispatch":
                "PASS: 494 XML text loader assertions; digest=0xae80e3675dcfd082",
        },
        "scope": "Rust übernimmt den Ladeablauf und die Datensätze für Absender, Verlauf, MERC-Mails, Mineralien, "
                 "Kampagnenereignisse, Ladehinweise, das A.I.M.-Archiv, Stimmen, E-Mails, Truppnamen, "
                 "Briefing mit bekannter Kapazität und Versandziele. Für kleine Porträts und das "
                 "A.I.M.-Archiv bestimmt Rust die Indizes und die Reihenfolge. Die Sprachauswahl "
                 "bestimmt Präfix und Anzahl der Meldungszeilen.",
        "limit": "Expat, VFS, Speicherbesitz und Zieltabellen bleiben in C++. "
                 "Grenzgrößen, fehlende Ressourcen und Ausnahmen werden simuliert.",
    },
    "palette": {
        "switch": "PALETTE",
        "target": "p710_native_palette_tests",
        "adapters": ("ImagePalette.cpp", "ShadingTables.cpp", "VideoObjectCore.cpp", "lighting.cpp", "Shade Table Util.cpp", "worlddef.cpp"),
        "engine_targets": {"Shade Table Util.cpp": "p710_engine_TileEngine",
                           "worlddef.cpp": "p710_engine_TileEngine"},
        "cpp_callers": {"Rotting Corpses.cpp": ("sgp::shades", {"BuildCorpse", "DirectCorpse"}),
                        "VideoObjectCore.cpp": ("sgp", {"ApplyObjectPalette"})},
        "additional_targets": ("p710_engine_TileEngine",),
        "test": "native_palette_tests.cpp",
        "extra_tests": {"native_lighting_tests.cpp": "p710_native_lighting_tests",
                        "native_tile_light_tests.cpp": "p710_native_tile_light_tests",
                        "native_base_light_tests.cpp": "p710_native_base_light_tests",
                        "native_light_sprite_tests.cpp": "p710_native_light_sprite_tests",
                        "native_light_pass_tests.cpp": "p710_native_light_pass_tests",
                        "native_light_ray_tests.cpp": "p710_native_light_ray_tests",
                        "native_light_path_tests.cpp": "p710_native_light_path_tests",
                        "native_light_face_tests.cpp": "p710_native_light_face_tests",
                        "native_wall_pass_tests.cpp": "p710_native_wall_pass_tests",
                        "native_light_color_tests.cpp": "p710_native_light_color_tests",
                        "native_shade_cache_tests.cpp": "p710_native_shade_cache_tests",
                        "native_rgb_distribution_tests.cpp": "p710_native_rgb_distribution_tests",
                        "native_shade_surfaces_tests.cpp": "p710_native_shade_surfaces_tests",
                        "native_object_palette_tests.cpp": "p710_native_object_palette_tests"},
        "test_define": "P710_TEST_RUST_PALETTE",
        "crate": "ja2_palette_ffi",
        "exclusive_header": "ja2_palette",
        "symbols": {"ja2_palette_rgb565_palette", "ja2_palette_rgb565_shaded_palette",
                    "ja2_palette_light_colors", "ja2_palette_lit_palette", "ja2_palette_shade_step",
                    "ja2_palette_shade_path", "ja2_palette_shade_cache",
                    "ja2_palette_rgb_distribution", "ja2_palette_shade_surfaces", "ja2_palette_object_palette",
                    "ja2_palette_object_palette_recipe",
                    "ja2_palette_rgb565_lighting_block", "ja2_palette_light_transfer",
                    "ja2_palette_base_light", "ja2_palette_shadows", "ja2_palette_true_light",
                    "ja2_palette_light_bounds", "ja2_palette_light_sprite", "ja2_palette_light_pass", "ja2_palette_world_ray",
                    "ja2_palette_light_template", "ja2_palette_natural_tile",
                    "ja2_palette_light_create", "ja2_palette_world_line", "ja2_palette_world_face", "ja2_palette_wall_pass"},
        "symbols_by_adapter": {
            "ImagePalette.cpp": {"ja2_palette_rgb565_palette", "ja2_palette_rgb565_shaded_palette",
                                 "ja2_palette_lit_palette"},
            "ShadingTables.cpp": {"ja2_palette_rgb565_lighting_block", "ja2_palette_object_palette"},
            "VideoObjectCore.cpp": {"ja2_palette_object_palette_recipe"},
            "Shade Table Util.cpp": {"ja2_palette_shade_path", "ja2_palette_shade_cache",
                                     "ja2_palette_rgb_distribution"},
            "worlddef.cpp": {"ja2_palette_shade_surfaces"},
            "lighting.cpp": {"ja2_palette_shade_step", "ja2_palette_light_colors",
                             "ja2_palette_light_transfer", "ja2_palette_base_light",
                             "ja2_palette_shadows", "ja2_palette_true_light",
                             "ja2_palette_light_bounds", "ja2_palette_light_sprite", "ja2_palette_light_pass", "ja2_palette_world_ray",
                             "ja2_palette_light_template", "ja2_palette_natural_tile",
                             "ja2_palette_light_create", "ja2_palette_world_line", "ja2_palette_world_face", "ja2_palette_wall_pass"},
        },
        "common": {
            "images.palette_matrix":
                "PASS: 16777216 base and 1572864 shaded RGB565 values; digest=0xf38f62904e28fc79",
            "images.palette_throughput":
                "PASS: palette throughput palettes=400000 values=102400000 digest=0xb59785777cf04b71",
            "images.tile_light": "PASS: 2117 tile light checks digest=0xf9141855f765b7e2",
            "images.natural_tile": "PASS: 795 natural tile cases digest=0x016f823cbd1f9ca5 bytes=250403",
            "images.base_light": "PASS: 1664 base light checks digest=0x7ef453c3e084aab3",
            "images.light_sprite": "PASS: 7726 light sprite checks digest=0x063d58bfeaf7b12d",
            "images.light_pass": "PASS: 34 light pass checks digest=0x85706c5547d6a105",
            "images.light_ray": "PASS: 672 light ray calls digest=0xc84a1729a3d80347 bytes=2104656",
            "images.light_ray_guards": "PASS: 18 light ray guards 41 file faults",
            "images.light_templates": "PASS: 51 light templates digest=0x69006099e28b821d bytes=3190392",
            "images.light_templates_guard": "PASS: light template slot, names and allocation exceptions",
            "images.light_creation": "PASS: 12 light creation cases digest=0x0c2ae1d2929be226 bytes=5352",
            "images.light_creation_guards": "PASS: light creation null name and maximum dimensions",
            "images.light_path": "PASS: 336 light paths digest=0x1f829bc67a9349bc bytes=546424",
            "images.light_transfer": "PASS: 3596 light transfer digest=0xf684c1e62dbf3c7f bytes=1376120",
            "images.light_color":
                "PASS: 65536 color pairs 256 banks 9 scenes tables=813 bytes=1797053 digest=0x23f379c337e824e1",
            "images.light_color_guards": "PASS: light color guards 4 rejections, single, default, shared",
            "images.shade_bank": "PASS: 11 shade sequences tables=466 bytes=451782 digest=0xbd0663eba9399e32",
            "images.shade_bank_guards": "PASS: 21 rejected shade targets and ranges",
            "images.object_palette": "PASS: 65 object palette cases bytes=40711 digest=0x3e428a0f81a20057",
            "images.object_palette_create":
                "PASS: 34 object palette creation cases bytes=31034 digest=0x56324e269978b394",
            "images.shade_surfaces": "PASS: 32 shade surface cases bytes=19440 digest=0x53450cd2f8a5b8a5",
            "images.shade_surfaces_guards": "PASS: 25 shade surface cases bytes=14392 digest=0xbc1faf9b8eb1024c",
            "images.rgb_distribution": "PASS: 148 rgb distribution cases bytes=44092 digest=0x92556a0ab404bf55",
            "images.rgb_distribution_guards": "PASS: 24 rgb distribution cases bytes=4740 digest=0x9091c160b1aef35d",
            "images.shade_cache": "PASS: 167 shade cache cases bytes=969052 digest=0x012f5b2413e8d346",
            "images.shade_cache_guards": "PASS: 8 shade cache cases bytes=728 digest=0x4b60582f11b0dc65",
            "images.wall_pass": "PASS: 2925 wall pass digest=0x312fb1c8fdf635d8 bytes=593220",
            "images.wall_pass_guards": "PASS: 61 wall pass guard checks",
            "images.light_face": "PASS: 499 light faces digest=0x9564244795c617d6 bytes=57000",
            "images.light_structures": "PASS: 7190 light structures digest=0xc3b06e7d6255837c bytes=549176",
            "images.light_tiles": "PASS: 11586 light tiles digest=0xa23068f7eb5ddab4 bytes=1496624",
            "images.lighting_tables":
                "PASS: 33 RGB565 lighting tables, 2162688 words; digest=0xf864464468592c61",
        },
        "dispatch": {
            "images.palette_rust_dispatch":
                "PASS: 2 allocation failures, 7 format fallbacks and 2 observed Rust batches",
            "images.tile_light_abi": "PASS: 65541 tile light ABI checks",
            "images.tile_light_dispatch": "PASS: 7 tile light dispatch checks",
            "images.natural_tile_abi": "PASS: 540 natural tile ABI checks",
            "images.natural_tile_dispatch": "PASS: 2 natural tile dispatch checks",
            "images.base_light_abi": "PASS: 273096 base light ABI checks",
            "images.base_light_dispatch": "PASS: 11 base light dispatch checks",
            "images.light_sprite_abi": "PASS: 12 light sprite ABI checks",
            "images.light_sprite_dispatch": "PASS: 5 light sprite dispatch checks",
            "images.light_pass_abi": "PASS: 21 light pass ABI checks",
            "images.light_pass_dispatch": "PASS: 3 light pass dispatch checks",
            "images.light_ray_abi": "PASS: 4 light ray ABI calls 25 traces",
            "images.light_ray_dispatch": "PASS: 7 light ray dispatch checks",
            "images.light_templates_abi": "PASS: 35 light template ABI checks",
            "images.light_templates_dispatch": "PASS: 3 light template dispatch checks",
            "images.light_creation_abi": "PASS: 19 light creation ABI checks",
            "images.light_creation_dispatch": "PASS: 7 light creation dispatch checks",
            "images.light_path_abi": "PASS: 145 light path ABI checks",
            "images.light_path_dispatch": "PASS: 3 light path dispatch checks",
            "images.light_transfer_abi": "PASS: 406 light transfer ABI checks",
            "images.light_transfer_dispatch": "PASS: 2 light transfer dispatch checks",
            "images.light_color_abi": "PASS: 131072 light color inputs 1280 palette entries",
            "images.light_color_dispatch": "PASS: light color dispatch 1 change 7 altered banks 3 consumers",
            "images.shade_bank_abi": "PASS: 971776 shade plans of 52 bytes",
            "images.shade_bank_dispatch": "PASS: 33 shade steps in 5 dispatch cases",
            "images.object_palette_abi": "PASS: 2663628 object palette ABI cases",
            "images.object_palette_dispatch": "PASS: 20 rejected object palette plans",
            "images.object_palette_create_abi": "PASS: 256 object palette recipe ABI cases",
            "images.object_palette_create_dispatch": "PASS: 20 rejected object palette recipes",
            "images.shade_surfaces_abi": "PASS: 73 shade surface ABI cases",
            "images.shade_surfaces_dispatch": "PASS: 7 shade surface edits in 7 runs",
            "images.rgb_distribution_abi": "PASS: 66004 rgb distribution checks",
            "images.rgb_distribution_dispatch": "PASS: 11 rgb edits 22 runs 57 steps",
            "images.shade_cache_abi": "PASS: 7344128 shade cache steps 1223 paths",
            "images.shade_cache_dispatch": "PASS: 7 shade cache edits 83 steps",
            "images.wall_pass_abi": "PASS: 61 wall pass ABI checks",
            "images.wall_pass_dispatch": "PASS: 10 wall pass dispatch checks",
            "images.light_tile_abi": "PASS: 427 light tile ABI checks",
            "images.light_tile_dispatch": "PASS: 3 light tile dispatch checks",
            "images.light_face_abi": "PASS: 40 light face ABI checks",
            "images.light_face_dispatch": "PASS: 2 light face dispatch checks",
            "images.lighting_rust_dispatch":
                "PASS: 512 substituted blocks consumed by shade and intensity tables",
        },
        "scope": "RGB565-Paletten, Schatten- und Intensitätstabellen sowie Knoten, Grundlicht, sieben Lichtschichten, Aufhellen und Abdunkeln, Kartenränder und Lichtquellen einschließlich Neuzeichnen, Türwechsel, Strahlverlauf, Lichtvorlagen, Anlage, Lichtwege, Strukturbeleuchtung, Wandkanten, direkter Lichtdurchlass, Wandtransluzenz, Lichtfarben, Aufbau und Dateicache der Schattentabellen, RGB-Masken, Geländedurchlauf sowie Besitz und Erzeugungsrezept der Objektpaletten. C++ verwaltet die Puffer und Listen.",
        "limit": "Sonderformate bleiben in C++. Die Tabellen verwenden Rust bei Standardrundung und Faktoren von 0 bis 1.",
    },
    "timer": {
        "switch": "GAME_TIMER",
        "target": "p710_native_game_timer_tests",
        "adapters": ("native_game_timer.cpp",),
        "test": "native_game_timer_tests.cpp",
        "symbols": {"ja2_game_timer_" + name for name in (
            "accepted_tick", "advance_clocks", "decide_tick", "next_wait", "update_countdown"
        )},
        "common": {
            "clock.original_gameplay_core":
                "PASS: 43 production gameplay timer checks; matrix_cases=216 digest=0xcd384180025b66fc",
            "clock.gameplay_countdown_stress":
                "PASS: throughput iterations=5000000 digest=0xa9cd4bedfa3f21f7",
        },
        "dispatch": {"clock.gameplay_rust_dispatch": "PASS: 25 Rust gameplay timer dispatch assertions"},
        "scope": "Fünf Timer-Übergänge. Worker, Zeitquelle, SDL, Callbacks und Engine-Zustand bleiben in C++.",
        "limit": "Die Negation von INT64_MIN ist in C++ undefiniert. Nur Rust prüft diese vier Grenzfälle.",
    },
    "clock": {
        "switch": "CLOCK",
        "target": "p710_native_clock_tests",
        "adapters": ("NativeClock.cpp",),
        "test": "native_clock_tests.cpp",
        "symbols": {"ja2_clock_" + name for name in (
            "get", "initialize", "is_ticking", "set_countdown", "shutdown"
        )},
        "common": {"clock.sgp_monotonic":
                   "PASS: 10 SGP monotonic clock assertions; gameplay timer and rollover deadlines separate"},
        "dispatch": {"clock.sgp_rust_dispatch": "PASS: 4 Rust SGP clock dispatch assertions"},
        "scope": "Zustandskern der SGP-Uhr. Öffentliche ABI und Datensymbole bleiben in C++.",
        "limit": "Der Test prüft Zeitinvarianten. Reale Laufzeiten sind nicht deterministisch.",
    },
}
FORMATS = ("stci.header_parity", "images.generate_fixtures", "images.resource_and_pixels",
           "resources.generate_fixtures", "resources.image_api", "objects.production_ownership",
           "vfs.generate_fixtures", "vfs.production_provider")
DIAGNOSTICS = ("sanitizer.asan.diagnostic", "sanitizer.ubsan.diagnostic")
VIEWPORT_CONSUMERS = {
    "input.original_cursor_contracts": ("p710_native_cursor_tests",
        "PASS: 134 assertions; authored cursor resources; private owned X11 cursor/barrier/warp; "
        "no desktop or human-input claim"),
    "input.cursor_offscreen_backend": ("p710_native_cursor_tests",
        "PASS: 90 assertions; authored cursor resources; offscreen SDL cursor state; no desktop or human-input claim"),
    "video.manager_contracts": ("p710_native_video_tests",
        "PASS: 291 real X11 video/extended-region checks; dirty transfers, ownership, locks and whole padded buffers; "
        "unbound scrolling safely refused"),
    "video.scroll_refresh_rollback": ("p710_native_scroll_refresh_tests",
        "PASS: 998 production scroll-refresh checks; allocation refusal, rollback, "
        "literal ordering and real X11 present; diagnostic hooks only"),
    "video.presentation_fit": ("p710_native_presentation_tests", None),
    "video.borderless_lifecycle": ("p710_native_presentation_tests",
        "Headless WM absent: verified clean fullscreen refusal; real desktop success is a separate required probe\n"
        "PASS: 6 presentation geometry/pixel/desktop assertions"),
    "input.manager_contracts": ("p710_native_input_tests",
        "PASS: 4384 assertions; real X11 window; SDL-queue injection (not human input)"),
}
INPUT_CONSUMERS = {
    "input.tactical_stance": ("p710_native_stance_tests",
        "PASS: tactical stance release, cancellation and next action (TB/RT)"),
    "ui.generate_fixtures": (None,
        "Wrote seven authored UI fixtures, including inventory-panel buttons"),
    "ui.pointer_payload_and_cursor_dispatch": ("p710_native_ui_payload_tests",
        "PASS: 52 UI payload/cursor checks"),
    "ui.button_sound_contracts": ("p710_native_button_sound_tests",
        "PASS: 209 native button sound routing/lifecycle/PCM assertions; authored assets, dummy device only"),
    "ui.checkbox_contracts": ("p710_native_checkbox_tests",
        "Native quick button allocation failed: image=0 x=-1 y=2 width=8 height=6 priority=31 buttons=0\n"
        "STCI: Invalid header or section bounds.\n"
        "PASS: 139 checkbox pixel/state/lifetime/help assertions; authored fixtures only"),
    "ui.mouse_button_contracts": ("p710_native_mouse_button_tests",
        "STCI: Invalid header or section bounds.\n"
        "Native quick button rejected: image=0 x=2 y=3 flags=32 priority=31 images=1\n"
        "PASS: 1932 UI contract assertions; synthetic owned-window SDL injection, no human-input claim"),
    "ui.original_menu_apis": ("p710_native_menu_api_tests",
        "PASS: 9001 native menu API assertions"),
    **{key: item for key, item in VIEWPORT_CONSUMERS.items() if key.startswith("input.")},
    "input.original_game_mouse_bridge": ("p710_native_game_mouse_tests",
        "".join(f"UI MATRIX {size} PASS\n" for size in (
            "1024x768", "1280x720", "1280x1024", "1366x768", "1600x900", "1920x1080",
            "2560x1080", "2560x1440", "3440x1440", "3840x2160"))
        + "PASS: 66379 original GameLoop mouse bridge assertions; real X11 owned window; "
        "synthetic SDL input, no human-input claim"),
}
TEXT_CONSUMERS = {
    "fileman.native_metadata": ("p710_native_fileman_metadata_tests",
                                "PASS: 52 native FileMan metadata/service assertions; owned temporary fixtures only"),
    "fileman.item_native_boundaries": ("p710_native_item_file_services_tests",
                                      "PASS: 28 native item/file boundary assertions; owned temporary files only"),
    "input.original_clipboard": ("p710_native_clipboard_tests",
                                 "139 original native clipboard checks passed; authored text on private X11 only"),
    "profiles.original_windows101_wire": ("p710_native_profile101_tests",
                                         "profile101: 2578 checks passed; original engine "
                                         "Load/crypto/conversion/competence, synthetic wire only"),
    "maps.original_static_placement_wire": ("p710_native_map_placement_tests",
                                           "map placement: 10219 checks passed"),
}
FORMAT_CONSUMERS = {
    "text.native_format_contracts": ("p710_native_format_tests", "native formatting: 44 checks passed"),
    "text.original_caller_capacities": ("p710_native_format_caller_tests", "32 caller capacity checks passed"),
    "text.original_font_layout": ("p710_native_font_layout_tests", "PASS: 92 native font layout assertions"),
    "rendering.generate_fixtures": (None, "Wrote four synthetic rendering STI fixtures"),
}
SURFACE_CONSUMERS = {
    "rendering.native_indexed_surfaces": ("p710_native_indexed_surface_tests",
                                          "PASS: 715 indexed/palette/half-size literal checks"),
    "rendering.production_interfaces": ("p710_native_render_tests",
                                        "STCI: ETRLE subimage span outside pixel section.\n"
                                        "STCI: ETRLE run exceeds declared width.\n"
                                        "PASS: 359 actual rendering assertions"),
    "rendering.menu_surface_resources": ("p710_native_surface_resource_tests",
                                         "STCI: ETRLE row missing terminator.\n"
                                         + "STCI: Invalid header or section bounds.\n" * 6
                                         + "PASS: 1644 resource-backed surface/stretch/shadow checks"),
    "rendering.original_vobject_bridges": ("p710_native_vobject_bridge_tests",
                                           "223 native video-object bridge checks passed"),
    "ui.original_menu_apis": ("p710_native_menu_api_tests", "PASS: 9001 native menu API assertions"),
    "rendering.original_background_buffers": ("p710_native_background_tests",
                                               "PASS: 246 production background/save-Z/lock checks"),
    "ui.generate_fixtures": (None, "Wrote seven authored UI fixtures, including inventory-panel buttons"),
    "images.generate_fixtures": (None, None),
    "resources.generate_fixtures": (None, None),
    "rendering.generate_fixtures": FORMAT_CONSUMERS["rendering.generate_fixtures"],
    "png.generate_fixtures": (None, None),
}
RASTER_CONSUMERS = {name: SURFACE_CONSUMERS[name] for name in
                    ("rendering.menu_surface_resources", "images.generate_fixtures", "png.generate_fixtures")}
SAVE_SHA256 = "2c80170d0b16480ac0ce870d81f9ee1a692d0735932df90049f31637ce8e3acf"


def save_tests(cmake):
    pairs = re.findall(r'^add_test\(NAME\s+(saves[.]\w+)\s+COMMAND\s+(p710_native_\w+|"\$\{Python3_EXECUTABLE\}")',
                       cmake, re.M)
    names = {name for name, _ in pairs}
    targets = {target for _, target in pairs if target.startswith("p710_native_")}
    require(len(pairs) == len(names) == 27 and len(targets) == 24
            and sum(target.startswith('"') for _, target in pairs) == 3,
            "Veränderte CMake-Registrierung der Spielstandtests")
    return sorted(names), sorted(targets)


def check_saves(results):
    saves = {name: text for name, text in results.items() if name.startswith("saves.")}
    data = json.dumps(saves, sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(data).hexdigest() == SAVE_SHA256,
            "Spielstandtests weichen von den 27 geprüften C++-Ausgaben ab")


class Run:
    def __init__(self, args):
        self.start = time.monotonic()
        self.args = args
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        self.path = directory(CACHE / "reports") / stamp
        self.path.mkdir()
        self.info = dict(start_utc=stamp, profil=args.profile, stufe=args.mode,
                         status="läuft", schritte=[], objekte={}, tests={}, adapter={}, konfiguration={})
        print(f"Bericht in {self.path}", flush=True)

    def prepare_source(self, *, fresh=False):
        self.info["commit"] = self("commit", ["git", "rev-parse", "HEAD"]).decode().strip()
        self.info["arbeitsstand"] = self("status", ["git", "status", "--short", "--branch"]).decode().splitlines()
        self.info["rust_sha256"] = input_hash()
        self.info["baum"] = prepare(self, fresh)

    def verify_source(self):
        ENGINE["verify_inputs"](BASE)
        require(checked_tree(CACHE / "source") == EXPECTED, "Enginebaum im Lauf verändert")
        require(input_hash() == self.info["rust_sha256"], "Rust-Eingaben im Lauf verändert")
        require(self("commit-ende", ["git", "rev-parse", "HEAD"]).decode().strip() == self.info["commit"],
                "Git-Stand im Lauf verändert")

    def __call__(self, label, command, build=CACHE, *, separate=False, expected=0, pass_fds=()):
        log = self.path / f"{label}.log"
        args = list(map(str, command))
        env = dict(os.environ, LC_ALL="C", CARGO_NET_OFFLINE="true", CARGO_TARGET_DIR=str(build / "cargo"),
                   CARGO_TERM_COLOR="never", PYTHONDONTWRITEBYTECODE="1",
                   P710_ORACLE_ENGINE=str(CACHE / "source"))
        if build.name == "sanitizer":
            env.update(ASAN_OPTIONS="detect_leaks=1:halt_on_error=1", UBSAN_OPTIONS="halt_on_error=1")
        start = time.monotonic()
        with log.open("xb") as output:
            result = sp.run(args, cwd=ROOT, env=env, stdout=output, stderr=sp.PIPE if separate else sp.STDOUT,
                            pass_fds=pass_fds)
        if separate:
            (self.path / f"{label}.stderr.log").write_bytes(result.stderr)
        elapsed = round(time.monotonic() - start, 3)
        self.info["schritte"].append(dict(name=label, sekunden=elapsed, rc=result.returncode,
                                          erwartet=expected, befehl=args))
        print(f"{label:<24} {elapsed:7.3f} s", flush=True)
        data = log.read_bytes()
        if result.returncode != expected:
            print((data + (result.stderr or b""))[-2400:].decode(errors="replace"), file=sys.stderr)
            raise RuntimeError(f"{label} endete mit Status {result.returncode}. Siehe {log.name}")
        return data

    def finish(self, status, error="", formatter=None, *, discard_logs=False):
        self.info.update(status=status, fehler=error, sekunden=round(time.monotonic() - self.start, 3))
        write_atomic(self.path / "bericht.json", json.dumps(self.info, indent=2, ensure_ascii=False) + "\n")
        markdown = (formatter or report)(self.info)
        if discard_logs:
            markdown = re.sub(r"\[([^\]\n]+)\]\([^()\n]+\.log\)", r"\1", markdown)
            markdown += "\nRohlogs werden nach erfolgreichem Fokuslauf verworfen.\n"
        write_atomic(self.path / "BERICHT.md", markdown)
        if discard_logs:
            for log in self.path.glob("*.log"):
                if not log.is_symlink() and log.is_file():
                    log.unlink()
        print(f"{status} in {self.info['sekunden']} s. {self.path}/BERICHT.md", flush=True)


def junit(path, expected):
    root = ET.parse(path).getroot()
    cases = root.findall(".//testcase")
    names = [c.get("name") for c in cases]
    require(len(names) == len(set(names)) and set(names) == set(expected),
            f"Unerwartete, doppelte oder fehlende CTests in {path.name}. Ist {names}, Soll {sorted(expected)}")
    for case in cases:
        require(case.get("status") == "run" and all(case.find(k) is None for k in ("skipped", "failure", "error")),
                f"CTest ohne Erfolg {case.get('name')}")
    return {c.get("name"): c.findtext("system-out", "") for c in cases}


def fileman_result(output, missing):
    # FileMan schreibt für jeden erwarteten Fehlversuch die lokale Uhrzeit in den Teststrom.
    for filename in missing:
        diagnostic = (
            r"FileMan: ========== [A-Z][a-z]{2} [A-Z][a-z]{2} [ \d]\d \d\d:\d\d:\d\d \d{4} ==========\n"
            + re.escape(f"File     :  {CACHE}/source/ext/VFS/src/Core/vfs_file_raii.cpp\n"
                        "Line     :  34\n"
                        "Location :  vfs::COpenReadFile::COpenReadFile(const vfs::Path &, vfs::CVirtualFile::ESearchFile)\n\n"
                        f'   file "{filename}" does not exist\n\n')
        )
        match = re.match(diagnostic, output)
        require(match, f"Unerwartete VFS-Diagnose für {filename}")
        output = output[match.end():]
    return output


def ctest(run, build, expected, candidates):
    xml = run.path / (build.name + ".xml")
    # Select each complete save suite. An omitted or shadowed profile key
    # must surface as an unexpected JUnit case, not skip the test silently.
    suites = ("save.", "saves.")
    patterns = [re.escape(name) for name in sorted(candidates) if not name.startswith(suites)]
    for prefix in suites:
        if any(name.startswith(prefix) for name in candidates):
            patterns.append(re.escape(prefix) + ".*")
    pattern = "^(" + "|".join(patterns) + ")$"
    needs_display = {"movies.original_bink_native_interfaces", "input.original_clipboard", "video.frame_transfers", "video.refresh_flow",
                     "video.frame_rust_dispatch", "video.refresh_rust_dispatch", *VIEWPORT_CONSUMERS}
    display = ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24 -nolisten tcp -noreset"] \
        if not needs_display.isdisjoint(candidates) else []
    run(build.name + "-ctest", [*display, "ctest", "--test-dir", build, "--no-tests=error", "-j", "4",
                                "-R", pattern, "--output-on-failure", "--test-output-size-passed", "1048576",
                                "--output-junit", xml], build)
    results = junit(xml, expected)
    for name, line in expected.items():
        if name == "text.original_xml_error_paths":
            results[name] = fileman_result(results[name], ["missing-sender.xml"] * 2 + ["missing-history.xml"] * 2
                                           + ["missing-campaign.xml", "missing-emails.xml"])
        if name == "text.original_xml_map_transitions":
            results[name] = fileman_result(results[name], [
                f"missing-{part}.xml" for part in ("minerals", "hints", "briefing", "shipping") for _ in range(2)])
        if name == "text.legacy_encrypted_utf16":
            results[name] = fileman_result(results[name], ["missing.edt"])
        if name == "video.presentation_fit":
            require(results[name].endswith("PASS: 3809788 presentation geometry/pixel/desktop assertions\n")
                    and results[name].count("MATRIX ") == 10, "Unvollständige Prüfung der Bildgeometrie")
        if name == "movies.original_bink_native_interfaces":
            # Nur die Adressen von FFmpeg und die Uhrzeit des erwarteten VFS-Fehlers wechseln.
            output = re.sub(r"(?m)^\[(swscaler|pcm_s16le|rawvideo) @ 0x[0-9a-f]+\]", r"[\1]", results[name])
            before, marker, after = output.partition("FileMan: ")
            require(marker and output.count(marker) == 1, "Fehlende oder mehrfache VFS-Fehlermeldung im Filmtest")
            results[name] = before + fileman_result(marker + after, ["absent.avi"])
            require(results[name].endswith("native movie checks: 117 (generated AVI only; Bink bitstream unverified)\n"),
                    "Unvollständige Prüfung des Videodienstes")
        if name == "fileman.native_metadata":
            results[name] = fileman_result(results[name], ["missing"])
        if line is not None:
            require(results[name] == line + "\n", f"Abweichende Ausgabe bei {name} in {xml.name}")
    run.info["tests"][build.name] = list(results)
    return results


def object_state(build):
    # Ninja blendet bei parallelen Cargo-Aufrufen einzelne Fortschrittszeilen aus.
    state = {}
    for item in json.loads((build / "compile_commands.json").read_bytes()):
        path = Path(item["directory"]) / item["output"]
        try:
            stat = path.stat()
        except FileNotFoundError:
            continue
        state[path] = stat.st_mtime_ns, stat.st_ino, stat.st_size
    return state


def cmake_build(run, build, source, options, targets):
    config = configure(build, source, options, run)
    run.info["konfiguration"][build.name] = config
    before = object_state(build)
    run(build.name + "-build", ["cmake", "--build", build, "--parallel", run.args.jobs,
                                "--target", *targets], build)
    verify_config(build, config)
    after = object_state(build)
    run.info["objekte"][build.name] = sum(before.get(p) != value for p, value in after.items())


def source_commands(commands, profile, name):
    entries = [item for item in commands if Path(item["file"]).name == name]
    if name in profile.get("engine_targets", {}):
        # Die separaten Kompilierproben erzeugen zusätzliche unverlinkte Objekte.
        target = profile["engine_targets"][name]
        entries = [e for e in entries if e["output"].startswith(f"CMakeFiles/{target}.dir/")]
    return entries


def adapter_commands(commands, profile, game_only, enabled=True):
    tests = (profile["test"], *profile.get("extra_tests", {}))
    for name in (*tests, *profile["adapters"]):
        entries = source_commands(commands, profile, name)
        if not enabled and name in profile.get("enabled_only", ()):
            require(not entries, f"Unerwartete Kompilierung bei ausgeschalteter Option für {name}")
            continue
        if name in tests or "runtime_target" not in profile:
            require(len(entries) == 1, f"Keine eindeutige Kompilierung für {name}")
            yield name, entries[0]
            continue
        # EDT wird für den isolierten Test und die Laufzeitbibliothek getrennt übersetzt.
        targets = (profile["runtime_target"], profile["target"])
        require(len(entries) == len(targets) and len({e["file"] for e in entries}) == 1,
                f"Unerwartete Übersetzungseinheiten für {name}")
        for target in targets:
            matches = [e for e in entries if e["output"].startswith(f"CMakeFiles/{target}.dir/")]
            require(len(matches) == 1, f"Keine eindeutige Kompilierung für {name} in {target}")
            if not game_only or target == profile["runtime_target"]:
                yield target + "-" + name, matches[0]


def check_cpp_callers(run, build, commands, profile, enabled):
    for source, (namespace, expected) in profile.get("cpp_callers", {}).items():
        matches = source_commands(commands, profile, source)
        require(len(matches) == 1, f"Keine eindeutige Kompilierung für {source}")
        entry = matches[0]
        flags = entry["command"].split()
        require(("-DP710_RUST_" + profile["switch"] in flags) == enabled,
                f"Falscher Schalter bei {source}")
        require(("-fsanitize=address,undefined" in flags) == (build.name == "sanitizer"),
                f"Falsche Instrumentierung bei {source}")
        obj = Path(entry["directory"]) / entry["output"]
        data = run(build.name + "-aufrufer-" + Path(source).stem, ["nm", "-uC", obj]).decode()
        direct = set()
        if enabled and source in profile.get("adapters", ()):
            direct.update(adapter_symbols(profile, source))
        if source == "NativeSurface.cpp" and "-DP710_RUST_ETRLE_BLIT" in flags:
            direct.update(SURFACE_ETRLE)
        if source == "Cinematics.cpp" and "-DP710_RUST_PLATFORM" in flags:
            direct.update(PLATFORM_SMKAUDIO | PLATFORM_SMKPLAY)
        if source == "NativeCinematicsBink.cpp" and "-DP710_RUST_PLATFORM" in flags:
            direct.update(PLATFORM_BINK)
        names = cpp_symbols(data, namespace, expected if enabled else set(), source, direct)
        run.info.setdefault("cpp_aufrufe", {}).setdefault(build.name, {})[source] = names


def check_adapter(run, build, profile, enabled, *, game_only=False):
    commands = json.loads((build / "compile_commands.json").read_bytes())
    check_cpp_callers(run, build, commands, profile, enabled)
    for name, entry in adapter_commands(commands, profile, game_only, enabled):
        flags = entry["command"].split()
        define = "P710_RUST_" + profile["switch"]
        is_test = name == profile["test"] or name in profile.get("extra_tests", {})
        if is_test:
            define = profile.get("test_define", define)
        define = "-D" + define
        require((define in flags) == enabled, f"Falscher Schalter bei {name}")
        require(("-fsanitize=address,undefined" in flags) == (build.name == "sanitizer"),
                f"Falsche Instrumentierung bei {name}")
        if is_test:
            continue
        obj = Path(entry["directory"]) / entry["output"]
        suffix = "-" + profile["switch"] if name in SHARED_ADAPTERS else ""
        data = run(build.name + "-adapter-" + Path(name).stem + suffix, ["nm", "-u", obj])
        actual = set(re.findall(r" U (ja2_\w+)$", data.decode(), re.M))
        source = Path(entry["file"]).name
        if source in SHARED_ADAPTERS:
            expected = shared_symbols(source, PROFILES, run.info["konfiguration"][build.name], flags)
        else:
            expected = adapter_symbols(profile, source) if enabled else set()
        require(actual == expected,
                f"Unerwartete Rust-Verweise in {name} bei {build.name} {sorted(actual)}")
        run.info["adapter"].setdefault(build.name, {})[name] = sorted(actual)


def header_functions(path):
    text = path.read_text()
    functions = set(re.findall(r"\b(ja2_\w+)\s*\(", text))
    require(functions, f"Keine ABI-Deklarationen in {path}")
    parsed = [name for name, _ in declarations(text)]
    missing = functions - set(parsed)
    require(not missing, f"Aufrufzähler erkennt in {path} diese Funktionen nicht {sorted(missing)}")
    require(len(parsed) == len(functions), f"Doppelte ABI-Deklaration in {path}")
    return functions


def header_symbols(build, options):
    if all(options.get("P710_RUST_" + switch) == "OFF" for switch in SWITCHES):
        return set()
    names, headers = set(), set()
    needed = {"ja2_tactical", "ja2_kit", "ja2_stci", "ja2_rust", "ja2_blit", "ja2_text", "ja2_clock"}
    optional = {p["exclusive_header"]: p for p in PROFILES.values() if "exclusive_header" in p}
    for header, profile in optional.items():
        if options["P710_RUST_" + profile["switch"]] == "ON":
            needed.add(header)
    for folder in (build / "foundation/generated", build / "generated"):
        for path in folder.glob("ja2_*.h"):
            if path.stem in optional and path.stem not in needed:
                # Bei einem Schalterwechsel kann die nicht verwendete Datei im Build bleiben.
                continue
            require(path.stem not in headers, f"Doppelter ABI-Header {path.stem}")
            functions = header_functions(path)
            if path.stem in optional:
                require(functions == optional[path.stem]["symbols"], f"Falsche ABI in {path}")
            names.update(functions)
            headers.add(path.stem)
    require(headers == needed, f"Falsche ABI-Header in {build.name} {sorted(needed ^ headers)}")
    return names


def export_groups(profile):
    # The linker can omit each unreferenced object of a shared archive independently.
    prefixes = profile.get("export_prefixes")
    if not (profile.get("separate_object") or prefixes):
        return ()
    symbols = set().union(*(adapter_symbols(profile, name) for name in profile["adapters"]))
    if not prefixes:
        return (symbols,)
    groups = tuple({symbol for symbol in symbols if symbol.startswith(prefix)} for prefix in prefixes)
    require(all(groups) and set().union(*groups) == symbols and sum(map(len, groups)) == len(symbols),
            "Mehrdeutige oder fehlende Gruppe von ABI-Symbolen")
    return groups


def separate_exports(profile):
    return set().union(*export_groups(profile))


def check_game(run, build):
    game = build / "p710_native_game"
    options = run.info["konfiguration"][build.name]
    names = header_symbols(build, options)
    optional = []
    if names:
        for profile in PROFILES.values():
            group = separate_exports(profile)
            require(group <= names, "Unvollständige ABI-Deklarationen")
            if options["P710_RUST_" + profile["switch"]] == "OFF":
                optional.extend(export_groups(profile))
    symbols = check_exports(run, build.name + "-symbole", game, names, optional_groups=optional)
    write_atomic(run.path / f"{build.name}-symbole.log", "\n".join(sorted(symbols)) + "\n")
    usage = run(build.name + "-hilfe", [game, "--help"])
    require(usage.startswith(b"Usage: p710_native_game "), "Keine gültige Hilfe")
    profile, assets = run.path / "profile", run.path / "assets"
    for path in (profile / "Maps/Temp", profile / "Temp", profile / "ShadeTables", assets):
        path.mkdir(parents=True, exist_ok=True)
    check = run(build.name + "-profil", [game, "--check-profile", "--profile", profile,
                                          "--settings", profile, "--temp", profile / "Maps/Temp",
                                          "--assets", assets])
    require(check == b"Native profile topology valid; game initialization was not invoked.\n",
            "Profilprüfung fehlgeschlagen")
    return symbols, usage, check


SAVE_RECORDS = (
    ("writer", "inventory_pool_save", "inventarschreiber", 1057,
     "a56a1b4a2b0679f8da29f3bca7a4a2a07061407d5a2f045fb4906eb7dc9f31e9"),
    ("pool-span", "inventory_pool_save", "ipqumfang", 29796,
     "f11d6bc6c027a39dfc62d4658a7e1cbd49420791b325c77bc09665a7b9d38852"),
    ("inventory", "inventory_pool_save", "inventarpools", 269104,
     "2066ec5b96ddf44f3559a46442708dabf9243c6373a52077d042d0a5a4891ed0"),
    ("fade-pause", "save_input", "einblendpause", 5505024,
     "eadd14237d7c50a4d21d2c75b25fba93a2073e5320d7f30195987e9f2942a735"),
    ("failure-route", "save_input", "fehlerweg", 2949120,
     "94894fac204084b47a782a4d0b948986a6426b85842bdc30f1e0a06d66c3b132"),
    ("completion", "save_input", "abschluss", 111456,
     "140e554cb6f372efd16727decc3993d806fd925892908bc8d252932929a34677"),
    ("load-slot", "save_input", "ladeplatz", 3293184,
     "878e54146516ba3883fdf466e9ef76726ea20aaab4ed0c0fc0ec1004e24023b5"),
    ("option-source", "save_input", "optionsquelle", 365568,
     "07db895bd9f5028ae0ae588e159163d2d6c7d1e85e670a7cbcab146c15075e6f"),
    ("fixed-span", "save_input", "taktik_uhr_umfang", 524360,
     "ab5086fc0bc93e45a278fce5c6bb88f761c03ea353227fc0f3ad828a72f595c2"),
    ("event-span", "save_input", "ereignisumfang", 102768,
     "e2f974a3df12bb551838c5cca25daae76b341d00700cbe46a422ef8ccde290c1"),
    ("input", "save_input", "lesepuffer", 8211,
     "432a314e127dec54a54d156bf791d4cb7ea1dc172569f3ddfafcb06587f2f1dc"),
    ("sector", "underground_sector_save", "sektormarkierungen", 40520,
     "1bd0110c05be84d7d4f900a6028c69ab7da8d4e2e260851751afc142b92e82b1"),
    ("schedule", "schedule_save", "tagesplaene", 289892,
     "18f86b80832b812cec24dc569e82638e95db2b78f55b960b9fc02c5cdf456210"),
    ("patrol", "militia_movement_save", "patrouillenwege", 16616,
     "ff4b55bbe9c4435d33b802a9e50588bb28b5335c1161551cab57abdc8673115c"),
    ("vehicle", "vehicle_save", "fahrzeuge", 61724,
     "11c10c4972cbfaf8447bf9590e209b98eae326436bc6b8f9c8206796a833dd81"),
    ("roster", "squad_save", "truppabfragen", 151424,
     "c902d5f7e4b10b5fb9f24c0af0ed9a2472a3aa1c007e2d0cdc9421decf036ffb"),
    ("squads", "squad_save", "truppzeilen", 85640,
     "698d1b06bb76b06c49911c0b282e9d722ddcef98fb2cb3b295e4bc925813e5e7"),
    ("movement", "strategic_movement_save", "gruppenformat", 16088,
     "4b643a14c55ce033d17b6c3261f9144ef313fe280ccc786a6e0b7a60844485e6"),
    ("groups", "strategic_movement_save", "gruppenkennungen", 65812,
     "ead25cc5521e2de882eae1e0f6218d0fed073d75db381ecf1aef798a3b1ba529"),
    ("embedded-files", "file_transfer_save", "dateiuebernahme", 28672,
     "50e84f22ba38cc7f5bdf936c5f77257352ccf1061567cd8ebbab6d6f3e03372f"),
    ("delivery", "delivery_save", "fahrzeugbewegung-bis-post", 80424,
     "e7d214dc8c32db5a5920d5527df8bdbe762c74722de6f521421f5e7eaa7b3a9f"),
    ("campaign", "campaign_save", "profile-bis-dialog", 180820,
     "98b7a37720286b677e9cc4177367c3ff72fe5b5d47b392b98d2bd16d9b6e9536"),
    ("postload", "postload_save", "korrekturen-nach-pufferfreigabe", 116248,
     "d7737f0fe5483633545dec7536ae239308d5d70b98cc7d05351b8067eb070e38"),
    ("selection", "inventory_pool_save", "fruehe-ipq-wahl", 48285,
     "fa5f75093e2731314b80abf52542e2e3b684a194cc1a030a3e91811771513279"),
    ("entry", "world_save", "erste-weltwahl", 1252992,
     "accb266dff2ccdeae787eefdc5bdbc31bd3e65d41146dcaa4bfff393b30f51e3"),
    ("restore-world", "world_save", "sektor-und-abschlusspruefungen", 599880,
     "4eacf5e4d4781f9e28e5da5f64eb1412e83f0e4eb8072ead5f0ae37e129e42a2"),
    ("pilot", "pilot_save", "pilot-bis-ueberfallplanung", 172144,
     "85ed78d6c8f623b4a7051eabcc50931326d34fcb75fdd8bd797677d44c2ea89a"),
    ("resume-modes", "resume_modes", "ladeabschluss-musik-test", 744960,
     "89ed01c2e95d34014c070e8f0c16a4066b1b58471c74096d444121415d10e45a"),
    ("resume", "resume_save", "ladeabschluss-bis-licht", 744960,
     "7e3c35883b5b0b25adadf1f14230a7fe86eaa44a629014d9716d9b7df3dcef4e"),
    ("reinforce", "reinforce_save", "ipq-bis-teamabschluss", 762408,
     "022a89d33e79fef52cf212a78db2a881a9d45f81705c71f74a6f2fc4c8f889d2"),
    ("final", "final_save", "pmc-bis-pufferfreigabe", 94704,
     "9dbbf734eb6f047b0d254b0c192476e05d64a2f98fe2a3e47a177ea751e902ac"),
    ("schedule-replace", "section_save", "zeitplanersatz", 44136,
     "dd437282f2c9a1328b4041baeb26b0350d00b4f92c023c355b5c74832aa27bce"),
    ("sections", "section_save", "ladeabschnitte", 330412,
     "1f3b9dda93fb28aa397b5042e297cb22f7e303eb969f5922a9c448080f3978b3"),
    ("mines", "mine_save", "minenlisten", 360048,
     "67d39453ae10286024c906d6a89c6b0bc8ca2d16b654568d83607bd73415293d"),
    ("general", "general_save", "allgemeine_spieldaten", 1575840,
     "3490eecacfc2c2d6e8ee276954952e31b9e46e809f39177a7be31b462a904f73"),
    ("dealers", "dealer_layout_save", "haendler_status", 230300,
     "ee7274dabf32663ce8ed3a686f774f9480a0893b158856114e9d59e82c57f4c3"),
    ("tables", "table_save", "schluessel_effekte", 954316,
     "f39ab9de3fbdb1085ea052da3a86eb1d6912ac68d7ebfd12cf5cbc1e3b3c196b"),
    ("scripts", "npc_script_save", "npc_skripte", 424128,
     "ce880ba52f7764c8aae12893b2bfcf29ed2229deccef77612affee02c6c2f841"),
    ("quote-replace", "npc_save", "zitatersatz", 30504,
     "8e8007a22c39dc5cdc2c98614acaa5f60bdd731f4c35311ea834ee0dfb27af2c"),
    ("npc", "npc_save", "npc_dialoge", 906624,
     "ac6bed062ff62bc65258fb23a7fc8d645060eef8d1846e1a9ea7c0d58cc8daa9"),
    ("quests", "knowledge_save", "spielwissen", 4995761,
     "f553fcfbcfe4c6b91d7b485055b377d4fbc30dd9eb9c05715241ae139099343f"),
    ("mapfiles", "map_file_save", "kartendateien", 558848,
     "0b5fdb72ef6d526830266b22c13d45f71e43cebd3d2758afd4e8ae1e34d2c37d"),
    ("restore", "save_header", "dateiabschluss", 10368,
     "e1e8115b7a98e7e8c75c0d840546206bf6542c33dab5f1fc2dec22a323b9b3d2"),
    ("embedded", "save_header", "eingebettete_dateien", 12480,
     "490e463b09454296de056281bc352f86dc26b71291859fd1c37ca14409d6ffc2"),
    ("soldier-body", "save_header", "soldatenkoerper", 22988,
     "8bae03602bd66402f7b210dc6ed99967f84934635f8bd2f87c4809df38c7a07f"),
    ("soldier-target", "save_header", "soldatenziel", 262144,
     "4d1d1f28657059d7f9190bcd7aea171e56c40bef8efdda34aad114210afff28a"),
    ("soldier-span", "save_header", "soldatentabelle", 352,
     "d864aa1acf6a574b38c8963b1d6a080487089b45531204ff953cdf6453415b8d"),
    ("file-mail-span", "email_save", "dateien_und_mail", 9264,
     "f72fb2224d299d974a64df209af72b2e73cc1aec4864e4d49c5473842e9750f9"),
    ("strategic-span", "strategic_movement_save", "strategieumfang", 608,
     "519ec9cf13bb8a9ee117ab853a1eca84fe682c554a2db0ea83f66729790c8278"),
    ("map-knowledge", "map_file_save", "kartenwissen", 13944,
     "cd980683ff24277633a7d391bf1951f2f1018443335e636310ecc2168a7a60de"),
    ("dialogue", "npc_save", "dialogumfang", 216656,
     "4b851e83007a2e98a6aba791abd69b1f30cc4b39cbfc9a94b73b5f6bb9f7cdf0"),
    ("dealer-replace", "dealer_layout_save", "haendlerposten", 6624,
     "89e9eee7af2130fd27c27fbcb08c8ad099088d07b6d05395e46582bc004655cc"),
    ("dealer-span", "dealer_layout_save", "haendlerumfang", 1984,
     "947d52d83f2e7a83b1a830b6d478a711ac49563e737c311431815b0ee8976338"),
    ("general-span", "general_save", "allgemeinumfang", 78328,
     "d10121f95bc3e3ef9d3dc7e8b024cad28dce866c8331ad0e9c697ca5a120c75c"),
    ("object-shell", "physics_save", "objekthüllen", 497288,
     "9dcd0f30d3850802810d9bba06e5e9fc596618f2c166591236dc0163e4432edd"),
    ("physics-replace", "physics_save", "physikwechsel", 18396,
     "7d0fccf022f88dc686d274806c536bdd828ef5faa9d0a55d50febbfe3d49f150"),
    ("flight-span", "physics_save", "flugumfang", 33560,
     "5ae67e684bbc6f7dd1d4b4bb1d0ba6c6dae160f0dc21bb9d879f9d6c23130a66"),
    ("turn-span", "explosion_queue_save", "luftangriff_und_unterbrechungen", 44360,
     "8addb4f4145e2cbda8ed7c3968a2796dbe67d6dda84d9cd8d0ed6d07a8aab3f0"),
    ("explosion-span", "explosion_queue_save", "explosionsumfang", 73352,
     "8e32c5d2688ea8ca7897f184cb3682e93be4b747ec4cb14a10efa14e835c8999"),
    ("garrison-links", "strategic_ai_save", "garnisonsverweise", 56320,
     "1c79bd42a3ba87a283ca9073ba7f7904d936a66e598b12674b9a9816ffaacffc"),
    ("ai-allocation", "strategic_ai_save", "kireservierungen", 172800,
     "48a7024b9afff2b19b41eae18ea6a7a952e89b2bcea5a6ba67db5087012e27dd"),
    ("strategic-ai-span", "strategic_ai_save", "strategische_ki", 736112,
     "441256e476dbddb40a590ea15ab2a7e8dd331e7e406c050adf79cecfdfd8887e"),
    ("cursor-replace", "item_cursor_save", "cursorwechsel", 17120,
     "a64a7a6400b62976853baa09132e2d37acf5608aba838a5855d454a49348087f"),
    ("cursor-span", "item_cursor_save", "cursorumfang", 380216,
     "525c190b107835fc73e763f5c240e95996a45093e551995b91cb204ce575638f"),
    ("backup-span", "npc_save", "npc_sicherungsumfang", 105084,
     "c3c130b755a1e721cd631b9d0475b9727b953fba2b2c29ae887e860a02ab0332"),
    ("leave-replace", "leave_item_save", "hinterlassenschaften", 53880,
     "74386d4f1de80289d14ed389d01858b84328a766340596726f5113874d896684"),
    ("delivery-commit", "leave_item_save", "lieferwechsel", 84544,
     "8f7993844e56e5f750a94d0b7601b653ba361493a7e4116a688dd0758da4bf42"),
    ("renewal-commit", "leave_item_save", "vertragswechsel", 163392,
     "aa49add8115a1ea9a95d5108fd53eca75ae90f5335c64a77c3df915d872bbb07"),
    ("delivery-span", "leave_item_save", "lieferumfang", 136560,
     "dd2a525a404041d2527f3e5b70b767b3283f621bad6ae56b847817856197d72d"),
    ("postal-span", "leave_item_save", "postumfang", 27128,
     "3400b8cd9eee4c3a922937cb78e000064d247a9c954942be5cc744845a3faed7"),
    ("campaign-span", "email_save", "kampagnenumfang", 797592,
     "57d97d08754f1537ed1fc73cbc41ee5efb077b7fc01e210f59b587dc49af25ff"),
    ("history-span", "email_save", "historienumfang", 12104,
     "248adfee849ce44d03c0ff9375803d83d1af84f83bc315adf580cdf968df9b12"),
    ("division-span", "email_save", "asdumfang", 2080,
     "2bf5939df8bde39d8dcab1a8963c31bbe37e308bed694c0bf06a0f3b071299f3"),
    ("militia-span", "email_save", "milizumfang", 2728,
     "b6e7e19a34d139831902536283e5883b8357aa4215565c9490190305982af341"),
    ("rebel-events", "email_save", "missionsereignisse", 14376,
     "68af2d7890df35d56ce2c85b5cf465e7f7adeb47484504269f60ee26c1c31022"),
    ("rebel-span", "email_save", "rebellenumfang", 16192,
     "0276c241044ddf0901da248aa410e043b21edefebe0611535a65d407ecf7c307"),
    ("soldier-paths", "save_header", "soldatenpfade", 8628,
     "4bc75642516a0ad3aac4a68c922d8b7818a463818f573623265fb8ea9092ddca"),
    ("soldiers", "save_header", "soldatenplaetze", 26300,
     "467284b155b498952b3b3a12445ad9046e2356e4d1befcec01f568026c1185e9"),
    ("profile-checksum", "save_header", "profilpruefsumme", 61776,
     "b23b90f360277e0abb8ad8ae1ec6a0828eb8f3c826ba8a0b729dc0580838dd8f"),
    ("profile-items", "save_header", "profilinventar", 1625656,
     "40ac9d99c254f0f4347fdc374242fedd05b20d0806c1e6cc7ed2925880e5b5d5"),
    ("opinions", "save_header", "profilmeinungen", 229248,
     "1a37722b3db9caf9f2fd563d0f7c352e20f0de05588915a4db7a9008149e0366"),
    ("opinions-legacy", "save_header", "alte-profilmeinungen", 272232,
     "0a8fbc3c03379b78b9c368374fad34fd2f0b957fd583dff9be406ccea3fa14eb"),
    ("profiles", "save_header", "profiluebernahme", 156468,
     "851a42672e7f7a74057f486f5fe502b0e857341db9b2b12f8c58260c051e46bc"),
    ("header-route", "save_header", "ladedialog", 64512,
     "88d89e94a53f1c85c8e194ff1d50f465e53c3fe29d3fc8537506f1b08e0585d8"),
    ("quick-load", "save_header", "schnellladestart", 61440,
     "003cefe5f8acf59ab10f78c90a48bbec8dae4d5c35255a9aaf0ff36fcd21d70e"),
    ("hints", "save_header", "spielstandhinweise", 475320,
     "4b35b9d23b6ff6d82cbc8828f0d81b0ee45a68b111d09cae2293ffd9628d4a17"),
    ("shortcut", "save_header", "spielstandtasten", 1491840,
     "ddf12b530c04764064e4eb26b31a760afc5793ddd71a0f0166dbf6e71b5bf7f6"),
    ("slot-selection", "save_header", "spielstandauswahl", 510976,
     "63f1813c4079606bb927bcb73cd7fe0a57e817a0449b734018142694dd749718"),
    ("slot-layout", "save_header", "spielstandansicht", 97536,
     "4c48c3376079d436ba57879d57f39a6cdb228410c3d611f888f5aa6d67b26f3c"),
    ("turn", "save_header", "spielstandwechsel", 20736,
     "5a43de2113c585a5d5125dee2cd4ddc63560919a3600cd22992f09be8dd5465b"),
    ("navigation", "save_header", "spielstandnavigation", 409600,
     "c5fb7025ec6f582632342f9151469e5b323e7f5d9aee58cfb3ea612472d2a5b0"),
    ("headers", "save_header", "spielstandkopf", 70364,
     "2d603e9e2df1f0ce7a296caa10e4ad050c8df02cf993e87ac68b62c86a1363f2"),
    ("dossier", "save_header", "laptopdokumente", 924888,
     "97aeaf9dd8994741c58774c29b9e935f771687dff541252a44d7a0ef219e6044"),
    ("posting", "save_header", "buchungen", 80704,
     "eb8a1b7a651fb4302ec5ce20b521062e84647a60ba7ad06bcc5d99440c1dc6f9"),
    ("finance", "save_header", "finanzsummen", 10468,
     "a8b6f5289f1f1dac0144d61647d201fa73f4109e933d056fbfb721b811d520b3"),
    ("pages", "save_header", "laptopseiten", 33648,
     "f735b75058210e48dfa93f7e7b1c0c0d12036eeec2db0a18f1f354953facd76f"),
    ("ledger", "save_header", "laptopdatensaetze", 22660,
     "45fde386adcbdb33d784ab6f04a9232386953dcf9f2a970d0563519b871215e9"),
    ("buffers", "save_header", "spielstandpuffer", 138600,
     "3344e3e9cef9aa0073f7cfd81a8642c041c58ecf64d903b79366469429363926"),
    ("mail", "email_save", "spielstandmail", 2220,
     "42cc0a85b0922b2e74831a6f4138423060b062fde21b36860a6f962714deae48"),
    ("display", "map_message_save", "kartenanzeige", 1368348,
     "d1de0332f6e6bb4a8eac89d3c5717498eef17e86d44946e7a96238b36bc1e8e2"),
    ("scroll", "map_message_save", "taktikmeldungen", 343056,
     "fc6c71cd8683787f195540da5a4f88cbfe13fa783a6123ed499e16c1835e231a"),
    ("tone", "map_message_save", "taktikton", 31824,
     "0e0291229bf6db1544f8aa2b85376845c6816cc1293cdd1a204a34117959bbe9"),
    ("route", "map_message_save", "meldungswege", 124152,
     "9fffa0d88a1dcd3a675e5adb5de98ad564b88fb63efc66f6bed3ad8c34c7364b"),
    ("written", "map_message_save", "meldungsbytes", 57575,
     "ff0d0442e09982692d3c9adebbdf8c0dc7739213ac535d96cd7060e81a62136a"),
    ("msg", "map_message_save", "kartenmeldungen", 410960,
     "b869f834fe34d8da4cbe3033df42289f077e97b7980cbf208d281bee2cac35f3"),
)


EVENT_RECORDS = (
    ("notice", "--notice-record", "fortschrittsmeldungen", 819240,
     "03e8013414d8158b38051429326b1faeb561b67aa4bd132d0a5a9b46cbb85edb"),
    ("standing", "--standing-record", "ansehen", 4310016,
     "198315b16328b469dd2372923ebbd33068896cbe6610356d6f16a4d9cec977ee"),
    ("speed", "--speed-record", "zeitbeschleunigung", 758160, "b021811c891f11ad6abbb002521263131c0b10442099f36e24363cdb042c6a14"),
    ("overlay", "--overlay-record", "spielerpause", 16948, "de5bb9ee84a8bf18e6ad62fd702cb41949dc1b5fd4570ca748e196c1da3c7cd5"),
    ("queue", "--queue-record", "ereignisdaten", 2064, "c7d9398e009b4b9666faec3c373876ce22275082956aa3685336cfee746801d2"),
    ("advance", "--advance-record", "uhrfortschritt", 57588, "ffb8349c81eb21f20786ee99124eebaa613ad9d911f0d512395f03736f34ea13"),
    ("route", "--route-record", "ereignisfolge", 1272, "8032c02d1cafeb587ca6d216136f32a2ccb742ad6b47d2576b3f2e9a57312ff8"),
    ("events", "--record", "ereignisse", 14972, "9a3e81f4569bb51d484bb6336169df068defb580f84298694f2ef3f2861c7aaa"),
    ("control", "--control-record", "zeitsteuerung", 19152, "ab51be3bf931c3e860dac788ec15385a7e3b8ac5e4a98d93b6de2f22f4fd5a00"),
    ("wire", "--wire-record", "uhrformat", 310784, "2a4bae6d9366c5a5f8714f8ad7aae87280887261b153f7593dc5508eec1be6fd"),
    ("tick", "--tick-record", "takte", 63120, "30bad07f8f26d21ab922c6696d591188eabe03b3a4a3848bbca0d680a0899f77"),
    ("world", "--world-record", "weltuhr", 79852, "03ee3e991ca2f03c93c60cb8e55de02f1665f0b4d587a43495d70ff7e6d3889f"),
)


LAPTOP_RECORDS = (
    ("paint", "--paint-record", "Textdarstellung", 12099692,
     "be3b094b22b3fab377018fc5ee47f3df4a00828738962f1ba64e15fa682fbcdf"),
    ("flow", "--flow-record", "Zeilenlisten", 211668,
     "77d13b5e1b6e2e07add5b50d5056732cd67abb2f62b2122f9a562c906297eef3"),
    ("trim", "--trim-record", "Textkürzung", 136228,
     "6d7d641cd959e6c18dca2cd410088ed2c8f90a856ce1e75c1ea0aaa789734529"),
    ("wrap", "--wrap-record", "Textumbruch", 1197572,
     "b7b4335e0be31f686c3f70327daa65151ec8779d8651f3e33081d49c8e1359e5"),
    ("origin", "--origin-record", "Textquellen", 330352,
     "3236146dea073d09b61466b7b0b18058cbcdf2e98dd60f61e5266f3e387ed466"),
    ("folio", "--folio-record", "Nachrichtenseiten", 94800,
     "de9e966bb449c066395bb7e0f2d18261fdd33695fafb321645d8d976ebac5bbe"),
    ("envelope", "--envelope-record", "Postfachzeilen", 722752,
     "279f57e6a09f809d7964e4a5b5c4fa809b0747f5b804d081127f7b061d78c1ff"),
    ("controls", "--controls-record", "postfachaktionen", 185840,
     "5eb1723f416765fdbc19024c3896051d4d50795cf68e2baf3c8af61bda130413"),
    ("post", "--post-record", "postkopf", 40600,
     "3aec49ed68fa1948f5ad36a34d4d64a65ed21d7814bcc62201451b849f2773d8"),
    ("shelf", "--shelf-record", "katalogspeicher", 54064,
     "80e63200b45f2fc30682258c77ca1a2c160c64f658e7efbda732201683a9ac74"),
    ("archive", "--archive-record", "dokumentenliste", 9948,
     "88c47f981ccf82ebe125c5bf20f9fd6768f19384573d13db612a389358a2ea78"),
    ("catalog", "--catalog-record", "zusatzkatalog", 65232,
     "ad04b23373e7b632918c37088495365d032f68c537f38e3e6c5f49c0c93b21bd"),
    ("document", "--document-record", "dokumentenspeicher", 47076,
     "994209b2e6be0f2fc62de630d79440367bb2e0cf2d724734a7a3c468bf40decd"),
    ("paper", "--paper-record", "seitenumbruch", 232524,
     "59bf82d74eb541ade8d906ca743b6c87c16f88e7c5ebfc3b37d090148fff5f47"),
    ("reader", "--reader-record", "dokumentennavigation", 144728,
     "1c07048abbdf8f80d7e488f47c535815351037170c1430ece49e1f6c70a27c56"),
    ("letter", "--letter-record", "nachrichtentext", 6868,
     "914eb78f136b6b8111935216948b638f3f0fda310f8f6e5b98e47f5c8ab5cff7"),
    ("mail", "--mail-record", "postfachsortierung", 10992,
     "6fa81b55c1e6026a87c61a47e7d65ec0ba32b3b1263de8858f79060bdaa71e87"),
    ("inbox", "--inbox-record", "postfachseiten", 8336,
     "bcfdbfb993160d94fa0a46c147218f6f2999b0734d83d0f7c49780a81ab38ff1"),
    ("job", "--job-record", "anstellung", 1851988, "eba182ac15195a19b85d89d1b63e3c165bc2a3b2e1b9e87709c81f15d837e94d"),
    ("due", "--due-record", "vertragsfristen", 635580, "89342a2145080ec2d544155abbe2b4bd467b3f425747d3c3118727e6e91f5914"),
    ("hire", "--hire-record", "einstellung", 187280, "40d60a31d4afc3819d333c62fbecd0f438361b1d9e59177e60ba9c3a890dead8"),
    ("terms", "--terms-record", "vertragskosten", 304128, "fdd72f434e16e9507c041771a4c7b106eee77e20096b8fe48372a61d84c31f2f"),
    ("consent", "--consent-record", "vertrag", 231084, "4e20c287faa0d577019f69d81c393638375447bfbf3f16ebc48e087c5d18d53e"),
    ("avail", "--avail-record", "verfuegbarkeit", 310780, "b804f87e64a022cd02f69af90da7c4fca8564df1df1996a012b340b2f4298a09"),
    ("noise", "--noise-record", "bildstoerungen", 112948, "7740a0b08e0d8c5d7883124de25684f0fcc9f33a3c15217dccd1587815891e4e"),
    ("conf", "--conf-record", "kontaktfenster", 188324, "45e938f8eb9924cf48f3c8e0247d15b3ae03d41111e64528b3442c29685ee29b"),
    ("member", "--member-record", "dossiernavigation", 834656, "ba07ee89ad27f43243b8664153a5065c4dafda450d5da9115471bda6fb5285a8"),
    ("nav", "--nav-record", "navigation", 386484, "34ce44bb7d527deba972ff2505d645ba5e421ff0b3f231cf2a19ca929d5e48cc"),
    ("roster", "--roster-record", "sortierung", 413144, "c853e441363c978c3f1d9c5310cb55e48399c0f7bc47e7de178b8dc3df711829"),
    ("device", "--device-record", "titelleiste", 79776, "c53fbbc7ac2abbf20ab3f644b6ec644274cd6fee100c314e30a997b070d5b73a"),
    ("web", "--web-record", "browser", 356144, "247be6283612321bd98b1d2d21dc77bc52d659b55ed9875d953bf25089bc568f"),
    ("laptop", "--record", "laptop", 64412, "06f0d8efb86150917a6f4271218489b5085b8d2ad9ff821a4a049495d15e5516"),
)


def check_weather_trace(reference, actual):
    """Zeige den ersten abweichenden Schritt vor dem Vergleich der Gesamtdigests."""
    row = struct.Struct("<6I")
    if reference != actual:
        limit = min(len(reference), len(actual))
        offset = next((i for i in range(0, limit, row.size)
                       if reference[i:i + row.size] != actual[i:i + row.size]), limit)

        def fields(data):
            part = data[offset:offset + row.size]
            return row.unpack(part) if len(part) == row.size else part

        raise RuntimeError(f"Wetterfolge in Zeile {offset // row.size + 1} abweichend. "
                           f"C++ {fields(reference)}, erhalten {fields(actual)}")
    require(len(actual) % row.size == 0, "Unvollständige Wetterzeile")


def weather_record(run, build, name, key, size, expected):
    target = PROFILES[run.args.profile]["extra_tests"][f"native_{name}_tests.cpp"]
    label = f"{build.name}-{name}"
    reference = (run.path / f"cpp-{name}.log").read_bytes() if build.name != "cpp" else None
    try:
        data = run(label, [build / target, "--record"], build, separate=True)
    except RuntimeError:
        log = run.path / (label + ".log")
        if reference is not None and log.is_file():
            check_weather_trace(reference, log.read_bytes())
        raise
    if reference is not None:
        check_weather_trace(reference, data)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == size and digest == expected,
            f"Wetterfolge {label} weicht von der ursprünglichen C++-Referenz ab")
    run.info.setdefault(key, {})[build.name] = {"bytes": len(data), "sha256": digest}


def compare_records(run, build, records, *, target=None):
    executable = target or PROFILES[run.args.profile]["target"]
    for name, mode, key, size, expected in records:
        data = run(build.name + "-" + name, [build / executable, mode], build)
        digest = hashlib.sha256(data).hexdigest()
        require(len(data) == size and digest == expected, f"C++-Referenz weicht ab für {name}")
        if build.name != "cpp":
            require(data == (run.path / f"cpp-{name}.log").read_bytes(), f"Abweichung bei {name}")
        run.info.setdefault(key, {})[build.name] = {"bytes": len(data), "sha256": digest}


def save_records(run, build):
    for option, target, key, size, expected in SAVE_RECORDS:
        data = run(f"{build.name}-{option}", [build / f"p710_native_{target}_tests", f"--{option}-record"], build)
        digest = hashlib.sha256(data).hexdigest()
        require(len(data) == size and digest == expected, f"{key} weicht von der C++-Referenz ab")
        if build.name != "cpp":
            require(data == (run.path / f"cpp-{option}.log").read_bytes(), f"Abweichung bei {key}")
        run.info.setdefault(key, {})[build.name] = {"bytes": len(data), "sha256": digest}


def xml_file_record(run, build):
    records = (
        ("files", "file", "xml_dateien", 8022, "567c8706a5a693b833eb6abcb8b119c51dc4fb9bcfcfa52ef2020bd582a1557a"),
        ("resources", "resources", "xml_ressourcen", 41997,
         "a66e12e49a6633c873e2840e9863b98bd2c5c2e0b78264c4fca649a3a09461c7"),
        ("post", "post", "xml_nachbereitung", 1471420,
         "9a8433c4220068fbc0005777f2cb412a17cc2d1762fcecbbf332f8aacc052a8b"),
        ("language", "language", "xml_sprache", 350526,
         "7a4feceac1791a8ad8c9cf7ecb0da717c8538eb9ad82b866e5e29410123e9e9a"),
    )
    for name, mode, key, size, expected in records:
        label = f"{build.name}-xml-{name}"
        data = run(label, [build / PROFILES["xml"]["target"], f"--{mode}-record",
                           run.path / (label + "-fixtures")], build)
        digest = hashlib.sha256(data).hexdigest()
        require(len(data) == size and digest == expected,
                f"XML-Dateiverarbeitung {mode} weicht bei {build.name} von der Referenz ab")
        if build.name != "cpp":
            require(data == (run.path / f"cpp-xml-{name}.log").read_bytes(), f"Abweichung der XML-Ladeabläufe {mode}")
        run.info.setdefault(key, {})[build.name] = {"bytes": len(data), "sha256": digest}


def file_record(run, build, results):
    generated = results.pop("vfs.generate_fixtures")
    require(generated == f"Generated 38 synthetic files and 23 archive cases in {build}/foundation/artifacts/vfs\n",
            "Unerwartete Ausgabe des VFS-Generators")
    provider, stamps = re.subn(r"========== [A-Z][a-z]{2} [A-Z][a-z]{2} [ \d]\d \d\d:\d\d:\d\d \d{4} ==========",
                               "[Uhrzeit]", results["vfs.production_provider"])
    provider = provider.replace(str(CACHE / "source"), "SOURCE")
    require(stamps == 9 and hashlib.sha256(provider.encode()).hexdigest() ==
            "e18320aff6845ac16dd8b9af8146875bc19c80829b4dc05395fa68c6c889aba0",
            "Abweichung bei den 302 VFS-Prüfungen oder ihren Fehlermeldungen")
    results["vfs.production_provider"] = provider
    rules = build / "foundation/p710_native_fileman_rules_tests"
    metadata = build / "foundation/p710_native_fileman_metadata_tests"
    for label, program, option, section, length, expected in (
        ("fileman", rules, "--record", "fileman", 373068,
         "813cffbc0217dbf9157beff46a832b3b876f3483e57c1905e4f09dddfa32e16c"),
        ("lifetime", rules, "--lifetime-record", "dateilebensdauer", 1132,
         "e38d339acd87e5887544a9c552df48ed04d69a517427d4e09c8cfed2fb09ab0e"),
        ("query-cycle", rules, "--query-cycle-record", "dateiabfragen", 1076,
         "b0e8316b730f6a2fdd9feb9063b5ae2f3763c0ac87f439632a2300e0f4120e02"),
        ("open-cycle", rules, "--open-cycle-record", "dateioeffnung", 88,
         "dac0f7c207e58cfa16f4c8f7f2a9475a589c231dc09711cdb9b34cdfa817c5a1"),
        ("cycle", rules, "--cycle-record", "dateizyklus", 3128,
         "cb93bbb6640cfd5c9eeb34d6454e9ed7def274d8ea89604b1297469a5667371e"),
        ("paths", metadata, "--paths-record", "dateinamen", 44304,
         "c43d960e7dc6ab6fd3e41e649f00a99d31832b39008cb21095f5bbf67f8365d4"),
        ("search", metadata, "--search-record", "dateisuche", 15352,
         "8c93227f7472d212218fbfb2bd69f672681f5f6d8bdf9317bd22ac93a32b4974"),
    ):
        data = run(f"{build.name}-{label}", [program, option], build)
        digest = hashlib.sha256(data).hexdigest()
        require(len(data) == length and digest == expected, f"Abweichung von der C++-Referenz für {label}")
        if build.name != "cpp":
            require(data == (run.path / f"cpp-{label}.log").read_bytes(), f"Abweichende Bytes für {label}")
        run.info.setdefault(section, {})[build.name] = {"bytes": len(data), "sha256": digest}


def audio_record(run, build):
    for suffix, option, section, size, expected in (
        ("ambient", "--record", "umgebungsklaenge", 258236,
         "94cd5f930353cf23fd4c7cb19660924ac787c41fe834cd8e49f76fad92cb4dee"),
        ("position", "--record", "tonquellen", 159012,
         "7c25cdb18e3fbe30d21278a2b2bdf4aeeebbe864a8f591efc0a01d65c2b3f02e"),
        ("levels", "--record", "raumpegel", 1212620,
         "4aeb2bdde4df7181dadeb2bfe771834bd45563ff6dd0350bf0811cd95076c0ea"),
        ("playlist", "--catalog-record", "titellisten", 808948,
         "dade884f440936c787a5dfe7d5d9f61e76744d204ae387004d0cd58124ac9329"),
        ("music", "--record", "musiksteuerung", 907488,
         "8143ba2d26ba23709909596d8bb7673abd82c0ac404ef75ba082eb901ee99206"),
        ("voice", "--voice-record", "stimmen", 65492,
         "36ed905d0d82b4cec00ddc299c452ab74849a8a24cb36a2a9db02e548cc0f098"),
        ("cache", "--cache-record", "audiocache", 1884,
         "9aee298fd72a55f8fe23f0c8f14aff8155c6b6b51157ceadf833fc5b2cdb66b5"),
        ("decode", "--record", "audiodecoder", 34182,
         "a4cb248ba415a2ad53e7e4de1fc701f845a76c31a6dc655e4ee2b35b1744bc59"),
        ("movie", "--record", "videodecoder", 9707,
         "17220159c275382b7edec5afb832088b7446069e0f08792cb32c44c7e8a9d82d"),
        ("media", "--record", "medienquellen", 18706,
         "98171fd63373e423181c72c181f38276a03217c13be624f79764383c910046b3"),
        ("button", "--route-record", "schaltflaechen", 1620704,
         "71818442cbbdb76517037545298ee0977be5fec90d9eb3837b123144dc634cd2"),
        ("pcm", "--record", "stereo", 101964,
         "ce478db4255e4fc259b730c52c493d17c14b17d66549320d0e7197a0e90b9773"),
        ("channels", "--channel-record", "audiokanaele", 1584464,
         "fac0045b59bd56c5aa8d001d59010e28442555802ca2699c06f99f0db0b05c6b"),
        ("schedule", "--schedule-record", "zeitsteuerung", 1017008,
         "46090fbd1b11f48751c958d5190dde1af9d27a04dbdabee1e51b4a054d9e4104"),
        ("refill", "--refill-record", "audiopuffer", 966640,
         "461d431bc74f7b311d0778ba17edb6e8597535b339e4565dab4202d78ff6bb88"),
    ):
        test = {"ambient": "p710_native_ambient_tests", "position": "p710_native_position_tests",
                "levels": "p710_native_level_tests",
                "music": "p710_native_music_tests", "playlist": "p710_native_music_tests",
                "decode": "p710_native_decode_tests", "movie": "p710_native_movie_decisions_tests",
                "media": "p710_native_media_tests", "button": "p710_native_button_sound_tests"}.get(
            suffix, "p710_native_mixer_tests")
        binary = build / test if suffix in {"music", "playlist", "levels", "position", "ambient"} else build / "foundation" / test
        data = run(f"{build.name}-{suffix}", [binary, option], build)
        digest = hashlib.sha256(data).hexdigest()
        require(len(data) == size and digest == expected, f"{section} weicht vom ursprünglichen C++-Stand ab")
        if build.name != "cpp":
            require(data == (run.path / f"cpp-{suffix}.log").read_bytes(), f"Abweichung bei {section}")
        run.info.setdefault(section, {})[build.name] = {"bytes": len(data), "sha256": digest}


def world_record(run, build):
    program = build / "foundation" / "p710_native_scroll_tests"
    for mode, section, size, sha in (
        ("world", "scrollrichtungen", 750691, "5fb6fc622482728d9e82d299c2aa81f4459c5da8eec342c8bbbbabab570a146f"),
        ("motion", "kamerasteuerung", 372670, "516e37ddfdf8707283c6d38b57140cbb6e74c60254e77e271f87ac6aa3d5b8ec"),
        ("grid", "raster", 630686, "4f12bcd086958dcdf1692190b5c157d72c9cfd9decd5b18805bf348695162bc6"),
        ("iso", "kartenposition", 917231, "74307da63df88608aa27b81617cbd33ce989518ea9f5ad99c950abfbf0688560"),
        ("camera", "sichtgrenzen", 1066564, "809f273c20bbe7fddd0dbf65014b7d8ba7ad038c680f6e47062a4ee1347ae311"),
    ):
        data = run(f"{build.name}-{mode}-scroll", [program, f"--{mode}-record"], build)
        digest = hashlib.sha256(data).hexdigest()
        require(len(data) == size and digest == sha, f"Abweichung von der Referenz bei {section} in {build.name}")
        if build.name != "cpp":
            require(data == (run.path / f"cpp-{mode}-scroll.log").read_bytes(), f"Abweichung bei {section}")
        run.info.setdefault(section, {})[build.name] = {"bytes": len(data), "sha256": digest}


def widgets_record(run, build):
    label = build.name + "-widgets-record"
    data = run(label, [build / "p710_native_widgets_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 167196 and digest == "2d0195fc0256ba393641a40bc63c8e1f242e2a3add60d68cd5ed34b50b792751",
            f"Schaltflächen bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-widgets-record.log").read_bytes(), "Abweichung bei den Menüschaltflächen")
    run.info.setdefault("menueelemente", {})[build.name] = {"bytes": len(data), "sha256": digest}


def intro_record(run, build):
    label = build.name + "-intro-record"
    data = run(label, [build / "p710_native_intro_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 30041 and digest == "a6c2a84f89befe9746bb3362c4ce0d6f86ab5a3e1090dd5c0f7c9354241e026d",
            f"Startphasen bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-intro-record.log").read_bytes(), "Abweichung beim Spielstart")
    run.info.setdefault("spielstart", {})[build.name] = {"bytes": len(data), "sha256": digest}


def splash_record(run, build):
    label = build.name + "-splash-record"
    data = run(label, [build / "p710_native_splash_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 33035 and digest == "f6af7cf9a3129801589eb74619f58afe09fafdc0c3f402a28e3ab0732c3d3dfb",
            f"Startbilder bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-splash-record.log").read_bytes(), "Abweichung bei den Startbildern")
    run.info.setdefault("startbilder", {})[build.name] = {"bytes": len(data), "sha256": digest}


def player_record(run, build):
    label = build.name + "-player-record"
    data = run(label, [build / "p710_native_player_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 24643 and digest == "4b86c38ec8edfb6f595f24e4888e6201e7e6a2780cd7a41bb89010544210f20d",
            f"Videoplayer bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-player-record.log").read_bytes(), "Abweichung beim Videoplayer")
    run.info.setdefault("videoplayer", {})[build.name] = {"bytes": len(data), "sha256": digest}


def smkaudio_record(run, build):
    label = build.name + "-smkaudio-record"
    data = run(label, [build / "p710_native_smkaudio_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 483634 and digest == "eeec321009208ff70c46467a49a4f7b1f98cf7f7880534c3e07bace260d592eb",
            f"SMK-Tonspurtest bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-smkaudio-record.log").read_bytes(), "Abweichung beim SMK-Tonspurtest")
    run.info.setdefault("smkspuren", {})[build.name] = {"bytes": len(data), "sha256": digest}


def binkblit_record(run, build):
    label = build.name + "-binkblit-record"
    data = run(label, [build / "foundation/p710_native_binkblit_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 35148 and digest == "8197031a0e9de138a25f316c94d839c3945b3f89633a09e9aa743eaa829c72e4",
            f"Bink-Bildtest bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-binkblit-record.log").read_bytes(), "Abweichung beim Bink-Bildtest")
    run.info.setdefault("binkbilder", {})[build.name] = {"bytes": len(data), "sha256": digest}


def smkblit_record(run, build):
    label = build.name + "-smkblit-record"
    data = run(label, [build / "foundation/p710_native_smkblit_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 30240 and digest == "030218e3f388309ca790342a1a8404e63d3b18b7a7dc8cfa2be569078a799c13",
            f"SMK-Bildtest bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-smkblit-record.log").read_bytes(), "Abweichung beim SMK-Bildtest")
    run.info.setdefault("smkbilder", {})[build.name] = {"bytes": len(data), "sha256": digest}


def bink_record(run, build):
    label = build.name + "-bink-record"
    data = run(label, [build / "p710_native_bink_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 101598 and digest == "5599dd8f4b9e131fb90b3de985e5b4df668eefe35a275c2c664086aefebfd071",
            f"Bink-Diensttest bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-bink-record.log").read_bytes(), "Abweichung beim Bink-Diensttest")
    run.info.setdefault("binkwiedergabe", {})[build.name] = {"bytes": len(data), "sha256": digest}


def smkplay_record(run, build):
    label = build.name + "-smkplay-record"
    data = run(label, [build / "p710_native_smkplay_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 126333 and digest == "9f2d47c9353f55810bb7a95778693dd26d19342dd0b66a661caeee39f070e63b",
            f"SMK-Videotest bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-smkplay-record.log").read_bytes(), "Abweichung beim SMK-Videotest")
    run.info.setdefault("smkwiedergabe", {})[build.name] = {"bytes": len(data), "sha256": digest}


def menu_record(run, build):
    label = build.name + "-menu-record"
    data = run(label, [build / "p710_native_menu_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 592412 and digest == "d1b1812eaa203ab823fb486f3eac64c308c19681f395b47e04ba215cf186ebed",
            f"Hauptmenü bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-menu-record.log").read_bytes(), "Abweichung beim Hauptmenü")
    run.info.setdefault("hauptmenue", {})[build.name] = {"bytes": len(data), "sha256": digest}


def progress_record(run, build):
    label = build.name + "-progress-record"
    data = run(label, [build / "p710_native_progress_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 318458 and digest == "2fd6fe68ca47ede4d46acb03bc01c0f9d9aab3e3c86d6680fe9e0c21f7e6abe8",
            f"Fortschrittsbalken bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-progress-record.log").read_bytes(), "Abweichung beim Fortschrittsbalken")
    run.info.setdefault("fortschritt", {})[build.name] = {"bytes": len(data), "sha256": digest}


def loading_record(run, build):
    label = build.name + "-loading-record"
    data = run(label, [build / "p710_native_loading_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 972236 and digest == "6e868eb47f8a7d2d00cd2508a42a374a475a864abecc3eafad477aa759c1ad42",
            f"Ladebilder bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-loading-record.log").read_bytes(), "Abweichung beim Ladebild")
    run.info.setdefault("ladebilder", {})[build.name] = {"bytes": len(data), "sha256": digest}


def fade_record(run, build):
    label = build.name + "-fade-record"
    data = run(label, [build / "p710_native_fade_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 58580 and digest == "81e0a77ea6fee038ff098ea2b4340392a2a7a226bc12ff8815e31cde5a28c8a8",
            f"Bildübergänge bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-fade-record.log").read_bytes(), "Abweichung beim Ein- und Ausblenden")
    run.info.setdefault("bilduebergaenge", {})[build.name] = {"bytes": len(data), "sha256": digest}


def screen_change_record(run, build):
    label = build.name + "-screen-change"
    data = run(label, [build / "p710_native_screen_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 315210 and digest == "5ebbef9f54115d7e8ee22392394267f4c29b5354c6fe126cb352d27300e0b89a",
            f"Bildschirmwechsel bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-screen-change.log").read_bytes(), "Abweichung beim Bildschirmwechsel")
    run.info.setdefault("bildschirmwechsel", {})[build.name] = {"bytes": len(data), "sha256": digest}


def main_record(run, build):
    label = build.name + "-main-record"
    data = run(label, [build / "p710_native_main_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 19101 and digest == "9637642fe9bec8e060004eb598dabe54914750ecdd8ba158494c95585e2e2907",
            f"Hauptprogramm bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-main-record.log").read_bytes(), "Abweichung im Hauptprogramm")
    run.info.setdefault("hauptablauf", {})[build.name] = {"bytes": len(data), "sha256": digest}


def platform_record(run, build):
    label = build.name + "-platform"
    data = run(label, [build / "p710_native_platform_tests", "--record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 1895597 and digest == "a9b2431f0985dc63143cb8fa61856d0a1f449d651d184ba90cf5d263228b3cbc",
            f"Plattformdienste bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-platform.log").read_bytes(), "Abweichung bei den Plattformdiensten")
    run.info.setdefault("plattformdienste", {})[build.name] = {"bytes": len(data), "sha256": digest}


def mount_record(run, build):
    label = build.name + "-mount"
    data = run(label, [build / "p710_native_runtime_tests", "--mount-record", run.path / (label + "-data")], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 76421 and digest == "8fbd3a7f454357d20d2622c6336a8a19558bd112b8b1cd1b174661319d0c9460",
            f"VFS-Profilaufbau bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-mount.log").read_bytes(), "Abweichung beim VFS-Profilaufbau")
    run.info.setdefault("profilaufbau", {})[build.name] = {"bytes": len(data), "sha256": digest}


def argument_record(run, build):
    label = build.name + "-arguments"
    data = run(label, [build / "p710_native_runtime_tests", "--arguments-record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 14370 and digest == "c0b7fb207f1c11bb2b83831074a52c41ee3694fc164b5124105cc4b06f788b93",
            f"Startoptionen bei {build.name} weichen von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-arguments.log").read_bytes(), "Abweichung bei den Startoptionen")
    run.info.setdefault("startoptionen", {})[build.name] = {"bytes": len(data), "sha256": digest}


def screen_record(run, build):
    label = build.name + "-screen"
    data = run(label, [build / "p710_native_runtime_tests", "--screen-record"], build)
    digest = hashlib.sha256(data).hexdigest()
    require(len(data) == 189320 and digest == "01be63cbb61ef77876a5df554b47a3c7db1c6eb1c86cdc061c47015e3ecef3a7",
            f"Bildschirmberechnung bei {build.name} weicht von der C++-Referenz ab")
    if build.name != "cpp":
        require(data == (run.path / "cpp-screen.log").read_bytes(), "Abweichung bei der Bildschirmberechnung")
    run.info.setdefault("bildschirm", {})[build.name] = {"bytes": len(data), "sha256": digest}


def frame_record(run, build):
    program = build / "foundation" / "p710_native_scroll_refresh_tests"
    for action, arg, section, size, sha in (
        ("transfer", "--frame-record", "bilduebertragung", 6912,
         "dc91c89c3b8ffde1ebf677ce6c53661e3774eaf67cae6bc436381bdcc4be3f3a"),
        ("refresh", "--refresh-record", "bildaufbau", 6939,
         "d5103404341480e23986bd8c1a95820ae0747f107603783967fdb81e68a32aee"),
    ):
        label = f"{build.name}-video-{action}"
        data = run(label, ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24 -nolisten tcp -noreset",
                           "env", "SDL_VIDEODRIVER=x11", program, arg], build)
        digest = hashlib.sha256(data).hexdigest()
        require(len(data) == size and digest == sha, f"{section} bei {build.name} weicht von der X11-Referenz ab")
        if build.name != "cpp":
            require(data == (run.path / f"cpp-video-{action}.log").read_bytes(), f"Abweichung bei {section}")
        run.info.setdefault(section, {})[build.name] = {"bytes": len(data), "sha256": digest}


def gui_record(run, build):
    root = build / "foundation"
    for label, command, size, sha in (
        ("confine", [root / "p710_native_keyboard_tests", "--confine-record"], 7175,
         "3c491c5e24b31e410063cb12accedb81c71a7924ef4fbb07033f521639ec901f"),
        ("coords", [root / "p710_native_keyboard_tests", "--coords-record"], 18071,
         "c6a188b626abf791080c8b0753378e177c109081eceb7114fa1e487329be9c2f"),
        ("clip", [root / "p710_native_keyboard_tests", "--clip-record"], 558688,
         "80213a35ae4f06ebb21e73b10939ab18b262f77adb80d41979b936be2590b889"),
        ("focus", [root / "p710_native_keyboard_tests", "--focus-record"], 192950,
         "48bc560962427c48942128bea29de4c6cf8789f125d5bd840bb37efe7ee2fff0"),
        ("keys", [root / "p710_native_keyboard_tests", "--keys-record"], 200434,
         "1bfa41f27cc9ec91014311a8effce0b68c5547855d80d17189c14cc41c54e6db"),
        ("ring", [root / "p710_native_keyboard_tests", "--ring-record"], 98944,
         "caba347f221307c1685c2414a354c36aaa50db103efd85302d6713dfe550c324"),
        ("help", [root / "p710_native_fast_help_tests", root / "artifacts/rendering", "--help-record"], 1207040,
         "06ebce77ecf73d9fdf67bbc716da57b8be79f4de5d30a1faf72056e8d923e0b2"),
        ("control", [root / "p710_native_game_mouse_tests", "--control-record"], 2804444,
         "ab88e8c0aa3d7c1ac1928ddb394b323bb68bb3e02e8b6c7ca2b943057fa76702"),
        ("sweep", [root / "p710_native_button_image_tests", root / "artifacts/buttons",
                   "--sweep-record"], 38716,
         "402e91be694b8c5158f3635eb42406a697173adaa4c172bd10ef42622b89033f"),
        ("pictures", [root / "p710_native_button_image_tests", root / "artifacts/buttons",
                      "--pictures-record"], 278036,
         "9680cdf946495a3361322f93f5899ef45772c284590ef3c2e5e5bbdba7bbfc0b"),
        ("decor", [root / "p710_native_generic_button_tests", root / "artifacts/generic-buttons",
                   "--decor-record"], 3932160,
         "299e75982a511591bedcbd1f1b5d1225dd815b133b26602f125b041634374255"),
        ("repaint", [root / "p710_native_generic_button_tests", root / "artifacts/generic-buttons",
                     "--repaint-record"], 395264,
         "30156e08fc642161665714edb4a8544715b429af104cfc40df839ccb2354b73b"),
        ("registry", [root / "p710_native_game_mouse_tests", "--registry-record"], 993300,
         "5acd2d8c8eb57df43f8b4fb6ccf6554e870a5e3cf6a8148d65e9751349bb6d4c"),
        ("pick", [root / "p710_native_game_mouse_tests", "--pick-record"], 262044,
         "eb6cb5e00db25cf08e8d78d9bf1ad453fce6e94d19dc93d0865cb265ed910c94"),
        ("region", [root / "p710_native_game_mouse_tests", "--region-record"], 380448,
         "f9321541af5ebb7d9811fbd8062231f21eb9055a5547add5a1b9e5f8f87e160a"),
        ("caption", [root / "p710_native_generic_button_tests", root / "artifacts/generic-buttons",
                     "--caption-record"], 3549320,
         "3018fd93f42abb93e6348ea3d8afc3daa39e20929812a616cd771a3c9f11c05b"),
        ("canvas", [root / "p710_native_generic_button_tests", root / "artifacts/generic-buttons",
                     "--canvas-record"], 69568,
         "1f38c355785f494309ff8c2336e5c453f2f3d990f093d55c661481d110c85cb2"),
        ("style", [root / "p710_native_generic_button_tests", root / "artifacts/generic-buttons",
                     "--style-record"], 3932,
         "e8f351b0ea559526a67abbf4d43041198ce7e231c36bd0fd28dbf7349efc6380"),
        ("parts", [root / "p710_native_generic_button_tests", root / "artifacts/generic-buttons",
                     "--parts-record"], 4540,
         "07c457982478d6fc3fe6893a3bab1aea109a7ef5d267fcf08e173ab1cf1da697"),
        ("flow", [root / "p710_native_game_mouse_tests", "--flow-record"], 1296,
         "2b6bde1bcdf595921e12287825d8ec0f7b4bec9f7cdf5b57f6fa3f676806a30f"),
        ("gui", [root / "p710_native_game_mouse_tests", "--gui-record"], 2789420,
         "8004aa9b8dc422702b7bc1221b3687c8a800b8e0d1477690ba6a925973b90211"),
        ("layout", [root / "p710_native_generic_button_tests", root / "artifacts/generic-buttons",
                    "--layout-record"], 984576,
         "118eae566f9a4df67b77e7603baf1154a31e07482540a96ca029e631cb127e47"),
    ):
        key = f"{build.name}-{label}"
        data = run(key, command, build)
        require(len(data) == size and hashlib.sha256(data).hexdigest() == sha,
                f"Die Eingabefolge {label} weicht vom ursprünglichen C++-Stand ab")
        if build.name != "cpp":
            require(data == (run.path / f"cpp-{label}.log").read_bytes(), f"Abweichende Eingabefolge {label}")
        group = {"keys": "tastatur", "ring": "eingabering", "focus": "fensterfokus",
                 "clip": "mausbegrenzung", "region": "mausregionen", "help": "maushilfe",
                 "pick": "regionsauswahl", "registry": "regionsliste"}.get(label, "schaltflaechen")
        run.info.setdefault(group, {})[key] = {"bytes": len(data), "sha256": sha}


def native(run, variant):
    focus = PROFILES[run.args.profile]
    milestone = run.args.mode == "milestone" and variant != "sanitizer"
    profiles = list(PROFILES.values()) if milestone else [focus]
    build = CACHE / variant
    options = engine_options(focus["switch"], variant)
    targets = [p["target"] for p in profiles]
    if run.args.profile == "fileman":
        targets.extend(("p710_native_vfs_tests", "p710_native_item_file_services_tests"))
    targets.extend(target for p in profiles for target in p.get("additional_targets", ()))
    targets.extend(target for p in profiles for name, target in p.get("extra_tests", {}).items()
                   if name not in p.get("enabled_only", ()) or options["P710_RUST_" + p["switch"]] == "ON")
    targets.extend(p["runtime_target"] for p in profiles if "runtime_target" in p)
    expected, candidates = {}, set()
    for profile in profiles:
        candidates.update(profile["common"])
        candidates.update(profile["dispatch"])
        candidates.update(profile.get("fixtures", ()))
        expected.update(dict.fromkeys(profile.get("fixtures", ())))
        expected.update(profile["common"])
        if options["P710_RUST_" + profile["switch"]] == "ON":
            expected.update(profile["dispatch"])
    saves = run.args.save_tests and variant != "sanitizer"
    if saves:
        names, binaries = save_tests((CACHE / "source/platform/linux/CMakeLists.txt").read_text())
        targets.extend(binaries)
        candidates.update(names)
        expected.update(dict.fromkeys(names))
    consumers = {"input": INPUT_CONSUMERS, "viewport": VIEWPORT_CONSUMERS, "format": FORMAT_CONSUMERS,
                 "surface": SURFACE_CONSUMERS, "raster": RASTER_CONSUMERS}
    for name, (target, line) in consumers.get(run.args.profile, {}).items():
        if target:
            targets.append(target)
        candidates.add(name)
        expected[name] = line
    if milestone:
        targets.append("p710_native_game")
        if run.args.profile in ("platform", "surface", "audio"):
            targets.append("p710_native_movie_tests")
            movies = {"movies.generate_fixtures", "movies.original_bink_native_interfaces"}
            candidates.update(movies)
            expected.update(dict.fromkeys(movies))
        if run.args.profile == "scroll":
            name = "tactical.original_sector_exit_cursor"
            targets.append("p710_native_team_slot_consumer_tests")
            candidates.add(name)
            expected[name] = "PASS: 24 sparse team-consumer assertions"
            name = "video.scroll_refresh_rollback"
            target, expected[name] = VIEWPORT_CONSUMERS[name]
            targets.append(target)
            candidates.add(name)
        if run.args.profile == "unicode":
            for name, (target, line) in TEXT_CONSUMERS.items():
                targets.append(target)
                candidates.add(name)
                expected[name] = line
        if run.args.profile == "palette":
            targets += ["p710_native_image_tests", "p710_native_object_tests"]
            images = {"images.generate_fixtures", "images.resource_and_pixels", "objects.production_ownership"}
            candidates.update(images)
            expected.update(dict.fromkeys(images))
    if variant == "sanitizer":
        targets.append("p710_sanitizer_probe")
        candidates.update(DIAGNOSTICS)
        expected.update(dict.fromkeys(DIAGNOSTICS))
    cmake_build(run, build, CACHE / "source/platform/linux", options, targets)
    for profile in profiles:
        check_adapter(run, build, profile, options["P710_RUST_" + profile["switch"]] == "ON")
    if run.args.profile == "fileman":
        cases = ("vfs.generate_fixtures", "vfs.production_provider", "fileman.native_metadata",
                 "fileman.item_native_boundaries")
        candidates.update(cases)
        expected.update(dict.fromkeys(cases))
        for name in ("fileman.native_metadata", "fileman.item_native_boundaries"):
            expected[name] = TEXT_CONSUMERS[name][1]
    if run.args.profile == "audio":
        candidates.add("ui.button_sound_contracts")
        expected["ui.button_sound_contracts"] = INPUT_CONSUMERS["ui.button_sound_contracts"][1]
        candidates.add("audio.native_sound_contracts")
        expected["audio.native_sound_contracts"] = None
    if run.args.profile == "events":
        weather_record(run, build, "weather", "wetter", 506304,
                       "afcd9b9a4a7596faf98463532f2edac200e8b7ea3f85192d39c0f489238b1763")
        weather_record(run, build, "forecast", "tagesprognose", 4272,
                       "8654f230b3643e74cda346b9e4b16a8ed08c8a937147780f02389c13386f780f")
        weather_record(run, build, "atmosphere", "sektorwetter", 13344,
                       "2c6723184039c24ce0455baef611d2b0abe24d55577f3ff970c18832751673ec")
        weather_record(run, build, "lightning", "gewitter", 47616,
                       "39785fb151fa1963fc19a1cf316c4d0db25e412ad6111407073a7e50c7cf24bc")
    if run.args.profile == "palette":
        compare_records(run, build, (("tile_light", "--record", "knotenlicht", 204744,
                                      "4893f2bc9603d41dee0fc040c5668d941bf43edae6d652c8927456b3e4c73ac8"),),
                        target=focus["extra_tests"]["native_tile_light_tests.cpp"])
        compare_records(run, build, (("natural_tile", "--layers-record", "lichtschichten", 250403,
                                      "86dea57aba7783d07521d05401162f969262ca706115a1d21d639da59fa7e598"),),
                        target=focus["extra_tests"]["native_base_light_tests.cpp"])
        compare_records(run, build, (("base_light", "--record", "grundlicht", 936072,
                                      "62f4595ed9d7730e0d2a6d6ae413558c80cb2f0144fd9432fcdd193289bafede"),),
                        target=focus["extra_tests"]["native_base_light_tests.cpp"])
        compare_records(run, build, (("light_sprite", "--record", "lichtquelle", 1184640,
                                      "5da751f2f9423cfc42ca1bc8c1e07c1d84c1ae2059b0496f302cc5fcd8d778d1"),),
                        target=focus["extra_tests"]["native_light_sprite_tests.cpp"])
        compare_records(run, build, (("light_pass", "--record", "lichtlauf", 3346032,
                                      "868f26142ca8bb86d6d975ef785bae77daae382e26d3ffade518c2aa1489d596"),),
                        target=focus["extra_tests"]["native_light_pass_tests.cpp"])
        compare_records(run, build, (("light_ray", "--record", "lichtstrahl", 2104656,
                                      "ad36b45fc3a383d878574f54a3d98d6f2c29277e93d2cb331350febc37c38739"),),
                        target=focus["extra_tests"]["native_light_ray_tests.cpp"])
        compare_records(run, build, (("light_templates", "--template-record", "lichtvorlagen", 3190392,
                                      "1dd07b2f652b08c57310b64595653a16bf233eace43bb63dc2735d27fa0ec3f7"),),
                        target=focus["extra_tests"]["native_light_ray_tests.cpp"])
        compare_records(run, build, (("light_creation", "--creation-record", "lichtstart", 5352,
                                      "134f96a088f1d3e227221c231bc811930ea9d82d96fa31af51ee4e282c919bff"),),
                        target=focus["extra_tests"]["native_light_ray_tests.cpp"])
        compare_records(run, build, (("light_path", "--record", "lichtweg", 546424,
                                      "0e45b1bc17d845e40f0632b74f1d60820b1e29f921a3af9c01cf7f43731622c2"),),
                        target=focus["extra_tests"]["native_light_path_tests.cpp"])
        compare_records(run, build, (("light_structures", "--structures-record", "lichtkanten", 549176,
                                      "a22bde904f0e2f3ff2f3ae771a45e9238c75d15eeb1f423de2b2b0859be91b2c"),),
                        target=focus["extra_tests"]["native_light_path_tests.cpp"])
        compare_records(run, build, (("light_transfer", "--transfer-record", "lichtuebertrag", 1376120,
                                      "434fe4c83c9792465484cd629fcab6606a7914eb72901135cac0d30d79c379aa"),),
                        target=focus["extra_tests"]["native_light_face_tests.cpp"])
        compare_records(run, build, (("object_palette", "--record", "objektpaletten", 40711,
                                      "f8bf173026f9d30ed1a1a0ade782785a4ea626a0244ec18963a247cb9eb338ba"),),
                        target=focus["extra_tests"]["native_object_palette_tests.cpp"])
        compare_records(run, build, (("object_palette_create", "--create-record", "objektpaletten-aufbau", 31034,
                                      "c35300cc791c4956a3420d3ac2ab8bfa02d89a32e6d2ca2d96e717f3b01e0a5d"),),
                        target=focus["extra_tests"]["native_object_palette_tests.cpp"])
        compare_records(run, build, (("shade_surfaces", "--record", "gelaendetabellen", 19440,
                                      "42d6eee1afb13860217a27ffa6cbfd93d5d62832e88b511b708c49599b7ca872"),),
                        target=focus["extra_tests"]["native_shade_surfaces_tests.cpp"])
        compare_records(run, build, (("rgb_distribution", "--record", "rgbmasken", 44092,
                                      "3c4b58ea5a863ab0567194ef21a6e8b015e479d41a97c6c3de2be4bba49779d3"),),
                        target=focus["extra_tests"]["native_rgb_distribution_tests.cpp"])
        compare_records(run, build, (("shade_cache", "--record", "schattencache", 969052,
                                      "26ba4d25f859a81798ad591d462583546ee9a4d5c413e0e77fbd6046223e8722"),),
                        target=focus["extra_tests"]["native_shade_cache_tests.cpp"])
        compare_records(run, build, (("light_color", "--record", "lichtfarben", 1797053,
                                      "1238ce4ae98cd98529a4a4535f56b2d6cb1bc870b945d9cefa4b142f33af7a36"),
                                     ("shade_bank", "--shade-record", "schattentabellen", 451782,
                                      "d17b5bd0521c15075fa512054ee0383706dfdc19c8ff7f83ac8a40263f12bf85")),
                        target=focus["extra_tests"]["native_light_color_tests.cpp"])
        compare_records(run, build, (("wall_pass", "--record", "wandtransluzenz", 593220,
                                      "e9a278a1395f7807fff4bb8f33324992392564c2966533e9faa8666b1154ae0d"),),
                        target=focus["extra_tests"]["native_wall_pass_tests.cpp"])
        compare_records(run, build, (("light_tiles", "--tiles-record", "lichtfelder", 1496624,
                                      "84a326f851a0d842d085ab4d94afa641141376f12e58d9ea4a7ffd8a4b52f1b7"),),
                        target=focus["extra_tests"]["native_light_face_tests.cpp"])
        compare_records(run, build, (("light_face", "--record", "strukturlicht", 57000,
                                      "107df2588a8e6a51b066fd26dd30b1b3359aa5b6df3befafe3a613159dcb6b10"),),
                        target=focus["extra_tests"]["native_light_face_tests.cpp"])
    results = ctest(run, build, expected, candidates)
    if run.args.profile == "events":
        compare_records(run, build, EVENT_RECORDS)
        compare_records(run, build, (("environment", "--record", "tageslicht", 33584,
                                      "d88fecd47532155eb1787c76c55136472d2a1170e7d5aa1f54c33c92f6fbf5bc"),),
                        target=focus["extra_tests"]["native_environment_tests.cpp"])
        compare_records(run, build, (("light_cycle", "--record", "lichtwechsel", 95313,
                                      "944760fc5cc56562282ebce6de6d86202c1bc95fe494869a4f25433035ee8e5b"),),
                        target=focus["extra_tests"]["native_light_cycle_tests.cpp"])
    if run.args.profile == "map":
        compare_records(run, build, (("map", "--record", "kartenfilter", 602112,
                                      "0d509a46b383e0eab37a7c8129e8f82e37543e1ae3638b5b948d39a0c8f5bfe9"),
                                     ("display", "--display-record", "farbansichten", 1622016,
                                      "0b86bd87e1d69ef175360a99e7d5292d3f21e8b8642b198b601558b3e29a3187"),
                                     ("geometry", "--geometry-record", "kartengeometrie", 278532,
                                      "ff92136d88ef39210e58b8541d1b2b4331813b34cea5e15998e14990ec697a6b"),
                                     ("roster", "--roster-record", "teamliste", 30728,
                                      "0af23ac6737b651011e9ffc812ec3f3d4d43231195a6455a2097a0995790e4ca"),
                                     ("selection", "--selection-record", "teamauswahl", 130636,
                                      "170eb2d0b7777fd019d6510a53d75126806adce09cc89e4318ff3c00c68bb596"),
                                     ("panel", "--panel-record", "teamgruppen", 138616,
                                      "7c57d9619ade9cdc6ad89f5ef7fb1ca888ebcfa8e8f053bcdb3da87f8ee8b03d"),
                                     ("highlight", "--highlight-record", "zeilenmarkierung", 130208,
                                      "51591e88cf31cd09c2893f7a64e9027fa7c773eb3e5bcca923d850b5ce9b0e6c"),
                                     ("messages", "--messages-record", "meldungsleiste", 592944,
                                      "f6eca1c722c351133e6a81024a02a804d4e02df3dbc476b723ac68d44a470dc2"),
                                     ("time", "--time-record", "kartentempo", 76000,
                                      "caae74c34e6ceb605b122d5f8f7eaf1e8f290a51605b8b26cacb42c2bbf5a390")))
    if run.args.profile == "laptop":
        compare_records(run, build, LAPTOP_RECORDS)
    if run.args.profile == "save":
        save_records(run, build)
    if run.args.profile == "fileman":
        file_record(run, build, results)
    if run.args.profile == "xml":
        xml_file_record(run, build)
    if run.args.profile == "audio":
        require(results["audio.native_sound_contracts"].endswith(
            "native_sound_tests: 292 checks passed; SDL dummy only; physical audio unverified\n"),
            "Unvollständige Prüfung des Audio-Managers")
        audio_record(run, build)
    if run.args.profile == "input":
        gui_record(run, build)
    if run.args.profile == "viewport":
        screen_record(run, build)
        frame_record(run, build)
    if run.args.profile == "surface":
        smkblit_record(run, build)
        binkblit_record(run, build)
    if run.args.profile == "platform":
        platform_record(run, build)
        main_record(run, build)
        screen_change_record(run, build)
        fade_record(run, build)
        loading_record(run, build)
        progress_record(run, build)
        menu_record(run, build)
        bink_record(run, build)
        smkplay_record(run, build)
        smkaudio_record(run, build)
        player_record(run, build)
        splash_record(run, build)
        intro_record(run, build)
        widgets_record(run, build)
    if run.args.profile == "ini":
        argument_record(run, build)
        mount_record(run, build)
    if run.args.profile == "scroll":
        world_record(run, build)
    if saves:
        check_saves(results)
    if run.args.profile == "timer":
        timer_wait_probe(run, variant)
    if "resources.generate_fixtures" in results:
        generator = results.pop("resources.generate_fixtures")
        require(generator == f"Generated 60 synthetic resource fixtures in {build}/foundation/artifacts/resources\n",
                "Unerwartete Ausgabe des Ressourcengenerators")
    if "images.generate_fixtures" in results:
        generator = results.pop("images.generate_fixtures")
        require(generator == f"Wrote 59 synthetic files and image_manifest.json in {build}/foundation/artifacts/images\n",
                "Unerwartete Ausgabe des Bildgenerators")
        for name, line in (("images.resource_and_pixels", "PASS: 300159 image checks, 303 loads, 73829 guarded draws"),
                           ("objects.production_ownership", "PASS: 76110 video-object/shading checks, 1050 whole-buffer owned-object draws")):
            if name in results:
                require(results[name].endswith(line + "\n"), f"Unvollständiger Bildtest {name}")
    return results, check_game(run, build) if milestone else None


def fixtures(run):
    build = CACHE / "formate"
    options = {"P710_ORACLE_ENGINE": str(CACHE / "source"), "P710_VFS": "ON",
               "P710_SANITIZERS": "OFF", "P710_STCI_DEFLATE_COMPARE": "OFF"}
    for key in FOUNDATION_SWITCHES:
        options["P710_RUST_" + key] = "OFF"
    cmake_build(run, build, RUST / "stci", options, [
        "stci_oracle", "p710_native_vfs_tests", "p710_native_resource_tests",
        "p710_native_image_tests", "p710_native_object_tests",
    ])
    results = ctest(run, build, dict.fromkeys(FORMATS), FORMATS)
    require("test native_fixtures ... ok\n" in results["stci.header_parity"], "STCI-Fixtures fehlen")
    slf = run("slf", ["sh", "rust/compare.sh", build / "native", "cpp"], build)
    require(b"test production_fixtures ... ok\n" in slf, "SLF-Fixtures fehlen")
    run.info["fixtures"] = ["native_fixtures", "production_fixtures"]


def compare_games(profile, cpp, rust):
    group = separate_exports(profile)
    require(group <= rust[0], "Unvollständige Rust-Spiel-ABI")
    added = profile["symbols"] if "exclusive_header" in profile else set()
    for exports in export_groups(profile):
        if exports.isdisjoint(cpp[0]):
            added = added | exports
    require(rust[0] - cpp[0] == added and not cpp[0] - rust[0], "Unerwartete Spiel-ABI-Differenz")
    require(cpp[1:] == rust[1:], "Unterschiede in Hilfe oder Profilprüfung")
    return dict(abi_cpp=len(cpp[0]), abi_rust=len(rust[0]), zusaetzlich=sorted(added),
                hilfe_sha256=hashlib.sha256(cpp[1]).hexdigest(),
                profil_sha256=hashlib.sha256(cpp[2]).hexdigest())


def execute(run):
    info, mode = run.info, run.args.mode
    profile = PROFILES[run.args.profile]
    run.prepare_source(fresh=mode == "milestone")
    if mode == "milestone":
        tests = run("helfer-tests", [sys.executable, "-B", "-m", "unittest", "discover",
                                     "-s", "rust", "-p", "test_*.py", "-v"])
        count = re.search(rb"^Ran ([1-9]\d*) tests in ", tests, re.M)
        require(count and tests.rstrip().endswith(b"\nOK"), "Gegenproben fehlen oder wurden übersprungen")
        info["gegenproben"] = int(count[1])
        checks = run("workspace", [sys.executable, "-B", "rust/check.py"]).decode()
        match = re.search(r"^Cargo  (\d+) bestanden, 2 ignoriert", checks, re.M)
        ignored = re.findall(r"^test (\S+) \.\.\. ignored", checks, re.M)
        require(match and sorted(ignored) == ["native_fixtures", "production_fixtures"],
                "Unerwartetes Cargo-Ergebnis. Siehe workspace.log")
        info["cargo"] = f"{match[1]} bestanden, 2 separate Fixture-Tests"
        run("dokumentation", [sys.executable, "-B", ".github/scripts/check_docs.py", "--rust"])
    else:
        cargo = run("cargo", ["cargo", "test", "--manifest-path", "rust/Cargo.toml",
                              "--locked", "--offline", "--lib", "-p", profile.get("core", "ja2-core"), "-p",
                              profile.get("crate", "ja2_clock_ffi")])
        counts = re.findall(rb"^test result: ok\. (\d+) passed; 0 failed; 0 ignored;", cargo, re.M)
        require(len([n for n in counts if int(n)]) >= 2, "Unvollständige Cargo-Testgruppen")
        info["cargo"] = f"{sum(map(int, counts))} bestanden"
    cpp, cpp_game = native(run, "cpp")
    rust, rust_game = native(run, "rust")
    require(all(rust[name] == output for name, output in cpp.items()),
            "Die gemeinsamen CTest-Ausgaben unterscheiden sich")
    info["ausgaben"] = {name: line.rstrip("\n").split("\n")[-1] for name, line in rust.items()
                        if not name.startswith("saves.")}
    if run.args.save_tests:
        info["spielstand_sha256"] = SAVE_SHA256
    if mode == "milestone":
        info["spiel"] = compare_games(profile, cpp_game, rust_game)
        if run.args.profile == "timer":
            timer_probe(run)
        elif run.args.profile == "palette":
            palette_probe(run)
        elif run.args.profile == "platform":
            main_probe(run)
        elif run.args.profile == "viewport":
            screen_probe(run)
        elif run.args.profile == "surface":
            surface_probe(run, PROFILES)
        elif run.args.profile in ("xml", "raster", "png", "ini"):
            if run.args.vfs_reference:
                build = CACHE / "reference"
                cmake_build(run, build, CACHE / "source/platform/linux", engine_options("ALL", "cpp"),
                            ["p710_native_game"])
                require(check_game(run, build) == (set(), *rust_game[1:]),
                        "Die VFS-Referenz enthält Rust-Symbole oder abweichende Hilfe- oder Profilausgaben")
            if run.args.profile == "ini":
                ini_probe(run, run.args.vfs_reference, ini_symbols=adapter_symbols(profile, "INIReader.cpp"))
                screen_probe(run, settings=True)
            else:
                probe = xml_probe if run.args.profile == "xml" else image_probe
                probe(run, run.args.vfs_reference)
        elif run.args.profile == "unicode":
            fixed_names_probe(run)
        elif run.args.profile == "format":
            host_format_probe(run)
        fixtures(run)
    if mode in ("milestone", "sanitizer"):
        san, _ = native(run, "sanitizer")
        for name in profile["common"] | profile["dispatch"]:
            require(san[name] == rust[name], f"Abweichung im Sanitizer-Lauf bei {name}")
        info["sanitizer"] = "ASan und UBSan für C++ mit zwei Diagnoseproben. LeakSanitizer aktiv."
    run.verify_source()


def report(info):
    focus = PROFILES[info["profil"]]
    lines = [f"# JA2-Parität für {info['profil']}", "",
             f"**{info['status']}** · {info['stufe']} · {info['sekunden']} s · {info['start_utc']}", ""]
    if info["fehler"]:
        lines += [info["fehler"], ""]
    lines += [f"Git {info.get('commit', 'unbekannt')} · [Arbeitsstand](status.log)",
              f"Rust-Eingaben {info.get('rust_sha256', 'unbekannt')}", ""]
    if "baum" in info:
        tree = info["baum"]
        lines += [f"C++ {tree['referenz']} mit {tree['patches']} Patches.",
                  f"Enginebaum {tree['status']}. {tree['dateien']} Dateien, "
                  f"{tree['zeitstempel']} Zeitstempel erhalten.", f"SHA-256 {tree['sha256']}", ""]
    lines += ["## Vergleich", "", f"P710_RUST_{focus['switch']} ist in cpp aus und in rust an. "
              f"Die übrigen {len(SWITCHES) - 1} Rust-Schalter sind in beiden Varianten an.", "",
              "| Variante | neue oder aktualisierte native Objekte | bestandene CTests |", "| --- | ---: | ---: |"]
    for variant, count in info["objekte"].items():
        tests = info["tests"].get(variant)
        result = f"[{len(tests)}]({variant}.xml)" if tests else "offen"
        if variant == "reference" and (info.get("xml_vfs_reference") or info.get("raster_reference")
                                       or info.get("png_reference") or "reference" in info.get("ini_vfs", {})):
            result = "nur VFS-Vergleich"
        lines.append(f"| {variant} | {count} | {result} |")
    lines += [""]
    for variant, record in info.get("tageslicht", {}).items():
        lines += [f"Tageslicht und Temperatur {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("lichtwechsel", {}).items():
        lines += [f"Lichtgruppen und Wetter {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("wetter", {}).items():
        lines += [f"Wetterfolge {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("umgebungsklaenge", {}).items():
        lines += [f"Umgebungsklänge {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("medienquellen", {}).items():
        lines += [f"Medienquellen {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("stereo", {}).items():
        lines += [f"PCM und Stimmen {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("xml_dateien", {}).items():
        lines += [f"XML-Ladeabläufe {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("xml_ressourcen", {}).items():
        lines += [f"XML-Ressourcen {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("xml_nachbereitung", {}).items():
        lines += [f"Porträts und Archiv {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("xml_sprache", {}).items():
        lines += [f"Sprachwahl {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("raster", {}).items():
        lines += [f"Rastergeometrie {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("kartenposition", {}).items():
        lines += [f"Kartenposition {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("sichtgrenzen", {}).items():
        lines += [f"Sichtgrenzen {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("kamerasteuerung", {}).items():
        lines += [f"Kamerasteuerung {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("scrollrichtungen", {}).items():
        lines += [f"Scrollrichtungen {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("hauptablauf", {}).items():
        lines += [f"Hauptprogramm {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, cases in info.get("hauptprogramm", {}).items():
        steps = sum(item["aufrufe"] for item in cases.values())
        lines += [f"Frühe Ausstiege des Spiels {variant} · {len(cases)} Fälle · {steps} Rust-Entscheidungen", ""]
    for variant, record in info.get("menueelemente", {}).items():
        lines += [f"Menüschaltflächen {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("spielstart", {}).items():
        lines += [f"Startphasen {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("startbilder", {}).items():
        lines += [f"Startbilder {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("videoplayer", {}).items():
        lines += [f"Videoplayer {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("smkspuren", {}).items():
        lines += [f"SMK-Tonspurtest {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for group, label in (("smkbilder", "SMK"), ("binkbilder", "Bink")):
        for variant, record in info.get(group, {}).items():
            lines += [f"{label}-Bildtest {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("binkwiedergabe", {}).items():
        lines += [f"Bink-Diensttest {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("smkwiedergabe", {}).items():
        lines += [f"SMK-Videotest {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("hauptmenue", {}).items():
        lines += [f"Hauptmenü {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("fortschritt", {}).items():
        lines += [f"Fortschrittsbalken {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("ladebilder", {}).items():
        lines += [f"Ladebilder {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("bilduebergaenge", {}).items():
        lines += [f"Ein- und Ausblenden {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("bildschirmwechsel", {}).items():
        lines += [f"Bildschirmwechsel {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("plattformdienste", {}).items():
        lines += [f"Plattformdienste {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("profilaufbau", {}).items():
        lines += [f"VFS-Profilaufbau {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("startoptionen", {}).items():
        lines += [f"Startoptionen {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("bildschirm", {}).items():
        lines += [f"Bildschirmgeometrie {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    if "anzeige_gegenproben" in info:
        lines += [f"Geänderte Rückgaben für Modus, Anzeigewahl und Skalierung · {len(info['anzeige_gegenproben'])} Gegenproben", ""]
    for variant, cases in info.get("bildschirmprofile", {}).items():
        lines += [f"Bildschirmwahl bis zur Videokonfiguration oder zur erwarteten Diagnose {variant} · {len(cases)} Profile", ""]
    for variant, record in info.get("bildaufbau", {}).items():
        lines += [f"Bildaufbau mit Rücknahme {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("bilduebertragung", {}).items():
        lines += [f"Bild- und Z-Puffer {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("fensterfokus", {}).items():
        lines += [f"Fensterfokus {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("tastatur", {}).items():
        lines += [f"Tastatur {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("eingabering", {}).items():
        lines += [f"Eingabering {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    for variant, record in info.get("schaltflaechen", {}).items():
        lines += [f"Eingabe {variant} · {record['bytes']} Bytes · SHA-256 `{record['sha256']}`", ""]
    if "cargo" in info:
        lines += ["Cargo " + info["cargo"] + ".", ""]
    if "gegenproben" in info:
        lines += [f"{info['gegenproben']} Gegenproben des Helfers bestanden.", ""]
    if "fixtures" in info:
        lines += ["SLF- und STCI-Fixture-Tests separat mit dem C++-Orakel bestanden.", ""]
    if "spielstand_sha256" in info:
        lines += ["Je 27 Spielstandtests in [C++](cpp.xml) und [Rust](rust.xml) bestanden. "
                  "Die Ausgaben der 24 nativen Tests und drei Quellprüfungen stimmen mit der "
                  f"C++-Referenz überein. SHA-256 `{info['spielstand_sha256']}`.", ""]
    for name, value in info.get("ausgaben", {}).items():
        lines.append(f"- {name} → {value}")
    if "spiel" in info:
        lines += ["", f"Beide Spielziele gelinkt. {info['spiel']['abi_cpp']} ABI-Symbole in cpp "
                  f"und {info['spiel']['abi_rust']} in rust stimmen mit den aktiven Headern überein. "
                  "Hilfe und Prüfung des synthetischen Profils sind bytegleich."]
    if "rust" in info.get("wartezeit", {}):
        lines += ["", "NextWait bestätigt je 1.300.061 Wartezeiten und Folgefristen in "
                  "[C++](cpp-wait.log) und [Rust](rust-wait.log). "
                  "Die [Gegenprobe](wait-gegenprobe.stderr.log) erkannte die alte "
                  "Überlaufabweichung nach DecideTick."]
    if "formatierung" in info:
        cases = info["formatierung"]
        lines += ["", f"Die ursprüngliche C++-Formatanalyse und die Rust-ABI stimmen bei "
                  f"[{cases['faelle']} Eingaben](formatierung.log) überein. "
                  f"{cases['angenommen']} angenommen, {cases['abgelehnt']} abgelehnt. "
                  f"{cases['knapp']} zu kleine Ziele blieben unverändert. "
                  "Die [Gegenprobe](formatierung-gegenprobe.log) erkannte ein geändertes Ausgabezeichen."]
    if "flaechen" in info:
        values = info["flaechen"]
        lines += ["", f"Flächenvergleich mit den Spielobjekten in {values['faelle']} Fällen. "
                  f"{values['bytes']} Bytes einschließlich Rückgaben, Pixeln und Zeilenenden "
                  f"stimmen überein. SHA-256 `{values['sha256']}`.",
                  "", "| Rust-Operation | Aufrufe | Ablehnungen |", "| --- | ---: | ---: |"]
        for name, (calls, rejected) in sorted(info["flaechen_abi"].items()):
            lines.append(f"| {name} | {calls} | {rejected} |")
        lines += ["", "Die Rechteckschatten enthalten absichtlich zu schmale Bereiche. "
                  "Die C++-Referenz lehnt dieselben Eingaben ab. Die Zielbytes bleiben erhalten."]
    if "namen" in info:
        names = info["namen"]
        lines += ["", f"Die ursprüngliche C++-Namensfunktion und die Rust-ABI stimmen bei "
                  f"[{names['faelle']} Feldern](namen.log) überein. "
                  f"{names['angenommen']} angenommen, {names['abgelehnt']} abgelehnt. "
                  "Die [Gegenprobe](namen-gegenprobe.log) erkannte ein geändertes Zeichen nach der ersten Null."]
    if "pulse" in info:
        pulse = info["pulse"]
        lines += ["", f"ApplyPulse im Spielobjekt hat {pulse['pulse']} angenommene Pulse verarbeitet. "
                  f"Je {pulse['pruefungen']} Prüfungen, {pulse['bytes']} gleiche Zustandsbytes. "
                  "Die [Gegenprobe](pulse-gegenprobe.stderr.log) erkannte den veränderten Countdown. "
                  "[C++](cpp-pulse.stderr.log) und [Rust](rust-pulse.stderr.log) zeigen die Aufrufzahlen. "
                  "Worker und Zeitquelle bleiben außerhalb dieser Probe."]
    if "palette" in info:
        lines += ["", "Der isolierte Adaptertest bestätigt zwei Allokationsfehler und sieben einzeln "
                  "geänderte Formatbedingungen. Im Standardformat verwendet dieser Test Kontrollwerte. "
                  "Die Matrix ruft die echte Rust-Bibliothek auf."]
    if "sanitizer" in info:
        lines += ["", info["sanitizer"] + " Die Rust-Interna sind nicht instrumentiert."]
    if "ini_vfs" in info:
        sides = ", ".join(info["ini_vfs"])
        lines += ["", f"Die INI-Prüfung umfasst sechs VFS-Profile je Variante ({sides}). "
                  "Alle Werte, Puffergrenzen und Fehlermeldungen stimmen mit den Sollbytes überein."]
    if "raster_sha256" in info or "png_sha256" in info:
        kind, formats = ("png", "PNG und JPC") if "png_sha256" in info else ("raster", "PCX und TGA")
        lines += ["", f"Der Bildvergleich erfasste {formats} in zwei VFS-Reihenfolgen "
                  "über die Spielobjekte für FileMan, HIMAGE und verwaltete Grafikflächen. "
                  "Defekte Dateien mit höherer Priorität wurden abgewiesen. Das vorher geladene Bild blieb erhalten.",
                  "", "| Gewinner | Vergleichsbytes | SHA-256 |", "| --- | ---: | --- |"]
        for layer, checksum in info[kind + "_sha256"].items():
            lines.append(f"| {layer} | {info[kind + '_bytes'][layer]} | `{checksum}` |")
        if info[kind + "_reference"]:
            lines += ["", "Beide Reihenfolgen stimmten zusätzlich mit dem reinen C++-Spielbau überein."]
    if "sprachprofile" in info:
        lines += ["", "| Sprachprofil | Auswahl, Meldungszeilen und Präfix | geprüfte Varianten |",
                  "| --- | --- | --- |"]
        profiles = info["sprachprofile"]
        for key, result in next(iter(profiles.values())).items():
            sides = ", ".join(side for side, cases in profiles.items() if cases.get(key) == result)
            lines.append(f"| {key} | `{result}` | {sides} |")
        lines += ["", "Die Probe endet nach der Bindung der Meldungstabelle vor der Video-Initialisierung."]
    if "xml_vfs" in info:
        lines += ["", "Fünf private VFS-Konfigurationen lieferten jeweils 1.028.000 gleiche Bytes für "
                  "Absender und Logbuch, 3.341.520 für zwei MERC-Mailtabellen und Mineralien sowie "
                  "4.955.540 für Ereignisse, Hinweise, das A.I.M.-Archiv, Stimmen und deren Verbraucher. "
                  "Die Stimmenauswahl ergab 1, 3, 0, 1. Ein Ladehinweis erreichte den umgeleiteten Textzeichner. "
                  "Die Probe prüfte vier E-Mail-Betreffe, zwei Minenüberschriften mit Mineralspalte "
                  "und zwei leere Minen ohne Mineralspalte. Zwei Konfigurationen variierten die Priorität "
                  "eines SLF-Archivs mit zwölf Einträgen gegenüber losen Dateien. "
                  "Die Listen umfassten 2.608 Prüfbytes mit vier Postfacheinträgen und drei "
                  "formatierten Truppnamen. Rust verarbeitete dafür 82 XML-Ereignisse. "
                  "Für Briefing, Sicherung und Versandziele stimmten 10.600.042 Bytes überein. "
                  "Die 123 Ereignisse ergaben zwei Briefingzeilen, drei Ziele und je eine Übersetzung. "
                  "Alle 13 XML-Lader führten je Konfiguration zusammen 24 Ladevorgänge mit 264 "
                  "geprüften Rust-Aufrufen aus. "
                  "Im Vergleichspaar war der Rust-SLF-Leser aktiv. "
                  "Der Rust-Tabellenkern für Absender und Logbuch verarbeitete je Lauf "
                  "56 Ereignisse und übernahm sechs Einträge. Die drei Tabellen mit zwei Textfeldern "
                  "meldeten jeweils 61 Ereignisse und sechs Übernahmen. Die vier Datensatzlader "
                  "verarbeiteten je Lauf insgesamt 217 Ereignisse und übernahmen je vier Einträge. "
                  "Im C++-Lauf gab es "
                  "keine XML-Aufrufe an Rust."]
        if info["xml_vfs_reference"]:
            lines += ["", "Der separate Referenzlink ohne Rust-Archive oder Rust-Exporte lieferte "
                      "in allen fünf Konfigurationen dieselben vollständigen Tabellen."]
    lines += ["", "## Grenzen", "", focus["scope"], focus["limit"],
              "Ein echter Spielablauf und ein Vergleich von Bild oder Spielstand sind hier nicht enthalten.",
              "", "## Einzelprüfungen", "", "| Protokoll | Sekunden | Exit |", "| --- | ---: | ---: |"]
    for item in info["schritte"]:
        label = item["name"]
        expected = f" (erwartet {item['erwartet']})" if item["erwartet"] else ""
        lines.append(f"| [{label}]({label}.log) | {item['sekunden']} | {item['rc']}{expected} |")
    lines += ["", "[Befehle, Buildoptionen, Prüfsummen und direkte Rust-Verweise](bericht.json)", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--keep-logs", action="store_true",
                        help="Rohlogs auch nach erfolgreichem Fokuslauf behalten")
    parser.add_argument("--save-tests", action="store_true",
                        help="zusätzlich 27 Spielstandtests beider Varianten gegen die C++-Referenz prüfen")
    parser.add_argument("--vfs-reference", action="store_true",
                        help="in den Abnahmen für xml, raster, png und ini zusätzlich alle VFS-Fälle ohne Rust prüfen")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--sanitizer", action="store_const", const="sanitizer", dest="mode",
                       help="zusätzlich C++ mit ASan, UBSan und LeakSanitizer prüfen")
    modes.add_argument("--milestone", action="store_const", const="milestone", dest="mode",
                       help="frisch rekonstruieren, Workspace, Formate, Spiel und Sanitizer prüfen")
    parser.add_argument("--jobs", type=int, default=12, help="parallele Build-Aufträge, Standard 12")
    parser.set_defaults(mode="fokus")
    args = parser.parse_args()
    if args.vfs_reference and (args.profile not in ("xml", "raster", "png", "ini") or args.mode != "milestone"):
        parser.error("--vfs-reference erfordert --milestone mit xml, raster, png oder ini")
    if args.jobs < 1:
        parser.error("--jobs muss positiv sein")
    with locked(CACHE):
        run = Run(args)
        try:
            execute(run)
        except (Exception, KeyboardInterrupt, SystemExit) as exc:
            run.finish("fehlgeschlagen", str(exc) or type(exc).__name__)
            raise
        run.finish("bestanden", discard_logs=args.mode == "fokus" and not args.keep_logs)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ET.ParseError, ValueError) as error:
        sys.exit(str(error))
