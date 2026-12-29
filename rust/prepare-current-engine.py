#!/usr/bin/env python3
"""Assemble the current integrated P710 engine from a pinned local Git commit."""

import argparse
import ctypes
import hashlib
import os
from pathlib import Path, PurePosixPath
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CPP_COMMIT = "b4652956ed9fc9df795d8e3efa22450c0a08d228"
EXPECTED_BASE_FILE_COUNT = 1891
EXPECTED_BASE_TREE_SHA256 = (
    "4988c3649d4fe9df692d875ed39ce16ae0386d527e18d792ae4239401b56e705"
)
EXPECTED_FILE_COUNT = 2137
EXPECTED_TREE_SHA256 = (
    "cc43bf281c670f15672302b2294425e3b6f3266a11d126e966069a97354bc477"
)
SOURCE_PATHS = (
    "Editor",
    "Ja2",
    "Laptop",
    "ModularizedTacticalAI",
    "Multiplayer",
    "Strategic",
    "Tactical",
    "TacticalAI",
    "TileEngine",
    "Utils",
    "cmake",
    "ext",
    "i18n",
    "lua",
    "platform",
    "sgp",
    "tests",
)
PATCHES = (
    (
        ROOT / "patches/rust-engine-integration-b465.patch",
        "65703fee1ff310b0f51f5b83d828d2df52daf055e532280ccd07b6f94f1e0014",
    ),
    (
        ROOT / "patches/sector-exit.patch",
        "47c62ca5567526071467ea83e3795ec87ba8ca5236c39130d57136bf7ba2df1e",
    ),
    (
        ROOT / "patches/kit-stacks.patch",
        "a124cc7ed508bf9bf5244ce8e467e26ff05e36dd909f2f6447957bdc859644e5",
    ),
    (
        ROOT / "patches/melee-battle-end.patch",
        "236ecb2a7eb2d16b4e5f385791d2053f55c00f776a90b78d817a0cbc860af060",
    ),
    (
        ROOT / "patches/rust-kit-integration-b465.patch",
        "4e636fe133da6fd62db755082f51aef1ae5782b10b32c3bfa658a25ddcda05f9",
    ),
    (
        ROOT / "patches/rust-stci-deflate-b465.patch",
        "ea3d4b2a07e91a6f6f16721f2ea4c935ccfbcec3d9c505977b9d464d57d6f274",
    ),
    (
        ROOT / "patches/rust-etrle-blit-b465.patch",
        "f04f4d65a5fd4b15f337faa5c6bf2e130336b483e674195f43fc3b456882f411",
    ),
    (
        ROOT / "patches/rust-etrle-outline-b465.patch",
        "3aa8950f4ada9bcca0dde83d6e882246dcc3a81769a15755a4bc9f787eb5db86",
    ),
    (
        ROOT / "patches/rust-etrle-outline-shadow-b465.patch",
        "7e6670f593ccee9bba4b33b3423fe5b1b325ae00e14fad81be6393a845ee665a",
    ),
    (
        ROOT / "patches/rust-etrle-shadow-b465.patch",
        "fb2685d138651adb4f51272aeae54d0ceace68085b1724cc08c52895305f4ee8",
    ),
    (
        ROOT / "patches/rust-etrle-table-z-b465.patch",
        "4b8e4dcdc4c33e029550e5f38dda1b0296258936a3975dcf46c28cd3460e6c7d",
    ),
    (
        ROOT / "patches/rust-etrle-world-z-b465.patch",
        "a35411bc0f2c5d57b80f0bd6c28ecd927f66b0415c2046b42da0ca5be0220cd2",
    ),
    (
        ROOT / "patches/rust-etrle-translucent-z-b465.patch",
        "f35cc9e196657ad630b221822c97401d37bda44132d2c254286a747556425316",
    ),
    (
        ROOT / "patches/rust-etrle-pixelate-z-b465.patch",
        "9b32f8e52847d97da7090302508604b83d50782b8c20238071218b88ec82368b",
    ),
    (
        ROOT / "patches/rust-etrle-obscured-z-b465.patch",
        "8f31113cbdfba68559974dc5a7cc3afdf89c2c9c6af22c1269bcf798a7a1e243",
    ),
    (
        ROOT / "patches/rust-etrle-outline-obscured-z-b465.patch",
        "ad424bde66a00d0ce46b49ecc52f942d93a7bc04f151d5a72a1a8359548c2861",
    ),
    (
        ROOT / "patches/rust-etrle-transshadow-b465.patch",
        "075a57a6d8d9071114b972d96c3558786af42293a1724c09dc7b7e80d8bf7687",
    ),
    (
        ROOT / "patches/rust-etrle-transshadow-alpha-b465.patch",
        "a025ccec4d1ccaa06ecced1c7b9ac7a7be31d71678fe5df02632448f65b5d35e",
    ),
    (
        ROOT / "patches/rust-etrle-outline-z-shadow-b465.patch",
        "123cd30c12b3137cd95c69e9925f14f89cf83ba3fb95864172d0772d252b2603",
    ),
    (
        ROOT / "patches/rust-etrle-land-gradient-b465.patch",
        "0ced838aeba1c0db9878ec29a45db0c04def600bc3b5993d0195995f40ec0f05",
    ),
    (
        ROOT / "patches/rust-etrle-tile-z-b465.patch",
        "b1116fe75e4c223bc5e1c29bab4ef18263107ec7445250f648aad6414a4da4bc",
    ),
    (
        ROOT / "patches/rust-stci-inflate-b465.patch",
        "7a21362c47f99a19dec37817bcc60f77f6cad65fa981f57f5adebc0f5357b248",
    ),
    (
        ROOT / "patches/rust-clock-b465.patch",
        "c52dedc931ac369e35f71a3ae726a1d048c54d771365fe3bcef717f9c4d16489",
    ),
    (
        ROOT / "patches/rust-capable-enemy-b465.patch",
        "a48092bd6386eaeafc6cb35751ebce0aa96d6ad02a060418e32f56777ca887a3",
    ),
    (
        ROOT / "patches/rust-recoil-b465.patch",
        "e2fa405d0dc3dbaef0f3b45c71c11d8c160739ac7c7d75ff9fbc9e1b503fca01",
    ),
    (
        ROOT / "patches/rust-encrypted-text-b465.patch",
        "6cae4030084d4a125dd979bc54f730d239ac743b21cb19aeebf81f3de0f7a255",
    ),
    (
        ROOT / "patches/rust-game-timer-b465.patch",
        "f0669dec0d2e1b8c80d6c487e7879a788c2ac96684a211e772400d06bb83dee6",
    ),
    (
        ROOT / "patches/rust-palette-b465.patch",
        "76ed95d398a7862a1ae7825f67da602ba5be00f9d864195e42f997fefe790907",
    ),
    (
        ROOT / "patches/rust-xml-text-b465.patch",
        "e61f4bb0e57192a851598df4216732c3e707aecb581fa1af077fe4b16e2dfc2b",
    ),
    (
        ROOT / "patches/rust-palette-batch-b465.patch",
        "3b0ce60281d04790bc3820d434690e905c46bb567f343c2c3f56a31146afc56c",
    ),
    (
        ROOT / "patches/rust-xml-ui-b465.patch",
        "97b9aeaf931a3c435b1bafbcb5dea2c5e173348646c87c0c62730247cb43efec",
    ),
    (
        ROOT / "patches/rust-native-text-b465.patch",
        "e0aa5a1829845598426554732426bdf6046963641272ec52f4576553cd6f17d4",
    ),
    (
        ROOT / "patches/rust-native-utf16-b465.patch",
        "769b4ce724525b3e217cbc1ace1fce38d44d2872e000f3dac3636470256c4b57",
    ),
    (
        ROOT / "patches/rust-xml-map-b465.patch",
        "a4f48d246aaa9a13a5ac7a50b6a3096f1351b6d9f14198854a4e03ccc56bcf90",
    ),
    (
        ROOT / "patches/rust-fixed-names-b465.patch",
        "d9b607c979b0fa6e1d7d00b1152c3227944526df6d2ab26cda4521008aa915b6",
    ),
    (
        ROOT / "patches/rust-native-format-b465.patch",
        "61f7f9fbeba730abc577b38d7b4d3a7abd436664a82706f6d6e9e8639291a642",
    ),
    (
        ROOT / "patches/rust-xml-table-b465.patch",
        "7f789564f887db3ec7e8728b6f72c9b1ed9059f2515fae72d716fcc0157c3b9b",
    ),
    (
        ROOT / "patches/rust-rgb565-lighting-b465.patch",
        "9465c572ee4e56a5aa83db87f29327d14636921532685c130a6798be795f3891",
    ),
    (
        ROOT / "patches/rust-xml-pair-b465.patch",
        "72fe9db7fc4b3110fd353949136e460e6d813bda467ea6b725b4bc2310ba26be",
    ),
    (
        ROOT / "patches/rust-surface-b465.patch",
        "385428f20f5a292dc68de3d6bd20e75a2a0d42b02a42740e65bb59e81f945239",
    ),
    (
        ROOT / "patches/rust-pcx-tga-b465.patch",
        "9c9449395c7ea0073eebadc8896adf08a4c30ccc959f9583173fb47ae368b7b7",
    ),
    (
        ROOT / "patches/rust-xml-record-b465.patch",
        "59c45fda6c10d43bf69487da412ec5b67f87276e6890d13fbe05c89e4754f4bd",
    ),
    (
        ROOT / "patches/rust-surface-image-b465.patch",
        "1acc201ffd3a3977c0c4635609533ee79c30e323e702c67c690e130af2dc60db",
    ),
    (
        ROOT / "patches/rust-png-jpc-b465.patch",
        "a724853e51afafc5e7f6a3eb60c0339939661e4e50a249b4e96bc1667ae22eec",
    ),
    (
        ROOT / "patches/rust-ini-b465.patch",
        "64801402e4cb6fb312f2b4ebb0f46caa6a230d4a82d3c6f70333dc9f4b8ccfcf",
    ),
    (
        ROOT / "patches/rust-xml-lists-b465.patch",
        "473b576990a2a66ca509e8c014cf92dcdcc360294974f9fb515b28eaf3b1face",
    ),
    (
        ROOT / "patches/rust-xml-map-records-b465.patch",
        "370c214a48776b66e9c0c90875395443ab8420298d2462984f406ceaebcc17fe",
    ),
    (
        ROOT / "patches/rust-scroll-b465.patch",
        "37e618b76fa02a575198e2ae3aa036d31fd55e5e5d79eb8ab5829d4178e4982c",
    ),
    (
        ROOT / "patches/rust-font-b465.patch",
        "740102b2fefd291d9559107a6e792542a641f1a0bed345609370144a11f0b670",
    ),
    (
        ROOT / "patches/rust-font-glyph-b465.patch",
        "f51ad7516eea072234a9d2981bf83d9b176eab5b56c1840522f3febd9cb1e1c6",
    ),
    (
        ROOT / "patches/rust-font-text-b465.patch",
        "7282c9b98e607c6a02acd554e484b81cf4f01a3d84c8e2b24393fc44bd31d249",
    ),
    (
        ROOT / "patches/rust-help-panel-b465.patch",
        "8ca755f19002727ff6b0e84187549491d404dda82f431605010f85a3428c0119",
    ),
    (
        ROOT / "patches/rust-help-glyphs-b465.patch",
        "c282b8f5eb3f546c2feab43c47f9ea20af3b18f980af1c5f869ac8b13a343a12",
    ),
    (
        ROOT / "patches/rust-viewport-b465.patch",
        "f6ffe57caccfee032b86639ea4a24985c8efef0975c598723add11f12e9b6edc",
    ),
    (
        ROOT / "patches/rust-video-regions-b465.patch",
        "691a401d0a5300194a59532b982b885003a83fc9a5648c47200f8f930f4381b8",
    ),
    (
        ROOT / "patches/rust-video-cursor-b465.patch",
        "5f3142a6da28f0b4a9e3843648c977adbaa80279c802c194fa3e2a823db5c252",
    ),
    (
        ROOT / "patches/rust-input-keys-b465.patch",
        "0a717c279c47ca08154d49cffbb30b251dd33f940f0ab51973a57357246d0f81",
    ),
    (
        ROOT / "patches/rust-input-mouse-b465.patch",
        "b09b8d7493b49ebf58061793d4a7fabea9c9857cc0fd4b1ecae1b04e09d4d4e1",
    ),
    (
        ROOT / "patches/rust-input-pointer-b465.patch",
        "235241992c1cef0b2d32d8a2dc98c5575657d7903ab01a245e807ca50dbd5d84",
    ),
    (
        ROOT / "patches/rust-input-queue-b465.patch",
        "fc5d5c7fb0d4b67f8de0b91560b015bf41a67c5af80b4f9f67be5fa2abbee59e",
    ),
    (
        ROOT / "patches/rust-input-buttons-b465.patch",
        "5299ad15fa897966e31c3b736494706f8926b81c4cfdd2057a6c52d3f49f9445",
    ),
    (
        ROOT / "patches/rust-input-button-layout-b465.patch",
        "110f80d670504073408faeace616927a8455b728e9eae678cc7b1016bb976ab2",
    ),
    (
        ROOT / "patches/rust-audio-mix-b465.patch",
        "fa8737fff275fc997c2edbeeb4789c7106fe88ac1146c2ca9b2098438bcf9c3b",
    ),
    (
        ROOT / "patches/rust-audio-channels-b465.patch",
        "bd0776c5293f7a0a997e1aa420f8a8cc7306212d0bc57cd40ae6bad0aa70fbc9",
    ),
    (
        ROOT / "patches/rust-audio-refill-b465.patch",
        "3504be4637404879daacf39960230e672511237f4ab2d059e131ea6433eb861c",
    ),
    (
        ROOT / "patches/rust-audio-schedule-b465.patch",
        "317b5db4256a0d1ee34fff415e865dcc2ef8a530fac2e86e89d7789c08e3564c",
    ),
    (
        ROOT / "patches/rust-audio-buttons-b465.patch",
        "f20d4ecbf66add6393ac7c612941705226f20085650422ce037b3f513a8a50a1",
    ),
    (
        ROOT / "patches/rust-fileman-b465.patch",
        "324aa71df1a662c78d8add74ccb17e506a84aad7b78b7a2ed25caff87ea05e25",
    ),
    (
        ROOT / "patches/rust-fileman-registry-b465.patch",
        "a464402d2b6177f55f1b593dfba695d18d33bcae9f1fd85c8b690363c031d746",
    ),
    (
        ROOT / "patches/rust-fileman-paths-b465.patch",
        "8f14e7e839a2bf95aebb403dbb099b8bdab31da227fab3f1f2308a4d315ee64c",
    ),
    (
        ROOT / "patches/rust-save-header-b465.patch",
        "561d7aaf465ea81156a567cc38267d23fd08cc47f286e180be58236d6c31e47b",
    ),
    (
        ROOT / "patches/rust-save-buffer-b465.patch",
        "fa1246d5f4d7942f4eb0c2f1a741268e9ae9c4e3ff1299c59907503bfc06819e",
    ),
    (
        ROOT / "patches/rust-save-mail-b465.patch",
        "bb8a88403cf76ce0ba2ad89a2bab77473fc95c45f4feda21199673db2b5d3cfa",
    ),
    (
        ROOT / "patches/rust-save-messages-b465.patch",
        "f6fccbaf8dc6e6b02ac967fbb72fac0bdc87c8dfd47195c3cd8b170d1838dd1d",
    ),
    (
        ROOT / "patches/rust-event-time-b465.patch",
        "9a76717f631b0272cf98604d94feaabfcc8db5314c2760c35255a6ab7a966227",
    ),
    (
        ROOT / "patches/rust-world-clock-b465.patch",
        "8a8887a2fc79d93b6e68db7ec048a4de49970dfe19069d5c8375ff024cbe598c",
    ),
    (
        ROOT / "patches/rust-world-tick-b465.patch",
        "7466df33b12211d054b8b317544c8799e24ca4064d30202ed633e3a7c62520a2",
    ),
    (
        ROOT / "patches/rust-clock-wire-b465.patch",
        "cc719b6208f5d0752565b65ea27b15238bfe7a99fa94b7b372e5adb5246c318f",
    ),
    (
        ROOT / "patches/rust-clock-control-b465.patch",
        "b60b15058545a4ac5f2ba1066c375e1482b30bf0470ffbe6c3a260d5c36041be",
    ),
    (
        ROOT / "patches/rust-laptop-records-b465.patch",
        "f611b4d8a805ec325c193743ac5cd3780c1b0d79789cd3c9230b72ad5c6d4bc2",
    ),
    (
        ROOT / "patches/rust-laptop-pages-b465.patch",
        "05bd73b489953fb66918cb58274f586d45c34e0614d83a8ae98277e7cb238dd6",
    ),
    (
        ROOT / "patches/rust-laptop-finance-b465.patch",
        "2a5cfe50b831819950000ca83a533dd2d41c63084220ed019fda877bb78b4036",
    ),
    (
        ROOT / "patches/rust-laptop-files-b465.patch",
        "6e510ddfbeee0656a54c9fa5e0705929ff4c6d57941d9a2a1cd4897c87b71024",
    ),
    (
        ROOT / "patches/rust-laptop-state-b465.patch",
        "8da226becf22d38c339e5202306da84bd99b675f2cb998f11aa79543859082ec",
    ),
    (
        ROOT / "patches/rust-laptop-web-b465.patch",
        "3aae544854c602599e48bd34d2ee5f86c825fb109bccb51d905830a5e6936708",
    ),
    (
        ROOT / "patches/rust-laptop-device-b465.patch",
        "29fff84a2b5eaec467977893ec81dda881ac1befe4cb20c676ffade100940032",
    ),
    (
        ROOT / "patches/rust-laptop-roster-b465.patch",
        "86547e0201017ca4d7079fa523537d52599fb71cf3ef7acfeb9c51c254f0a624",
    ),
    (
        ROOT / "patches/rust-laptop-navigation-b465.patch",
        "04fecd28d67a14b4a3c6bc02b047bfd64281004727c6836c76b58be8d57083d5",
    ),
    (
        ROOT / "patches/rust-laptop-member-b465.patch",
        "1520f46edc08fea0a145caf1b5cfc14e61c003f07172a4a2f9e601e7ffed383f",
    ),
    (
        ROOT / "patches/rust-laptop-conference-b465.patch",
        "042f3cace2ee293293487e1d75314f25a2c6564d002420723ddc42fcfe83b2e6",
    ),
    (
        ROOT / "patches/rust-laptop-noise-b465.patch",
        "a60e2ea75fbddc1d715c16e19f0d7f809ca69ff56a363755f74a8514b4f87e1f",
    ),
    (
        ROOT / "patches/rust-laptop-availability-b465.patch",
        "326583fcd784f58b9d22ecdc4a10f1f323ee035f92cc7ce7a3af1b05d39ea113",
    ),
    (
        ROOT / "patches/rust-laptop-consent-b465.patch",
        "11db73c6324a8fa147672913a8c5e2022590c8148c57fbb2464288203228d56a",
    ),
    (
        ROOT / "patches/rust-laptop-terms-b465.patch",
        "efb039e4bc2df258d6fc9fc95b80afdd36d870873a2ae79707ca1e76072f0ee4",
    ),
    (
        ROOT / "patches/rust-laptop-hiring-b465.patch",
        "941d375447cd43891b8e38f145e70725ee704335a11c4967ce464cb69ca735ac",
    ),
    (
        ROOT / "patches/rust-save-posting-b465.patch",
        "b94d0a6e994f24754ae619214f7a947f657006977a3e73787be64d7ef181ef86",
    ),
    (
        ROOT / "patches/rust-laptop-due-b465.patch",
        "7938fe8c151f245aecc79d9e35683227ffbb9ce216767a009728124afdf4f079",
    ),
    (
        ROOT / "patches/rust-event-route-b465.patch",
        "bd2a36b22420f218f00e814965368c9cf88f1e66a6668077d5639f33e0e62f49",
    ),
    (
        ROOT / "patches/rust-clock-advance-b465.patch",
        "d9ea8b3250db877a3bacd6db8e25b6364c0cf6ccc4d188b33fe68f5ea1503e3c",
    ),
    (
        ROOT / "patches/rust-ini-layers-b465.patch",
        "715c5f6b96c4fdd3a37ad39bfec94577b19a3d5a49f6b4638210667beaca5e64",
    ),
    (
        ROOT / "patches/rust-ini-numbers-b465.patch",
        "62c70d1bcf75ddbb215d0ca2f249f593fb347a0e9c790431ad41fb1b16148b1e",
    ),
    (
        ROOT / "patches/rust-laptop-employment-b465.patch",
        "b243ae4712b61ca9f3614b93e2635ce6c131a5cbbb19d7f63065ba70415d291c",
    ),
    (
        ROOT / "patches/rust-event-record-b465.patch",
        "d3d68b187ed94fde026c3abb385bc752f3b22e63a960f4839315c2a0ccdd82cd",
    ),
    (
        ROOT / "patches/rust-clock-overlay-b465.patch",
        "f26e16d4eb82d090d7c8bb4e06f50045703c60b6033ee87eb6ecdecb11bb3c64",
    ),
    (
        ROOT / "patches/rust-clock-compression-b465.patch",
        "e7f3b984d65c3cfd1fbe3cca6b23be41c66131568054474aaf35f63e8e30963f",
    ),
    (
        ROOT / "patches/rust-map-filters-b465.patch",
        "a5edae025ccc61bf04546ffbd138a82fc9d02303044665a1ad14235ef2e3e3a4",
    ),
    (
        ROOT / "patches/rust-map-display-b465.patch",
        "9c5353117eafad46e6b773d1b9d117cb4b57e32c5e9d083bb6ba5da7803ccbb5",
    ),
    (
        ROOT / "patches/rust-map-geometry-b465.patch",
        "ddb37f19c04fc280476eb1a4e7fa51f781b7acd311551da987c0687a17c4cf15",
    ),
    (
        ROOT / "patches/rust-map-roster-b465.patch",
        "bf4feabc598a8ad30e5a62d7b4b24dd2e0bd01ceb392873583241b1bc60b57b3",
    ),
    (
        ROOT / "patches/rust-map-selection-b465.patch",
        "43d9626a9f567f9b0d77f9ffa340101bb460168d7169e7bb978a45cbcc74f0be",
    ),
    (
        ROOT / "patches/rust-map-panel-b465.patch",
        "f138bf850bff4bde1d28274d39f98b10881230d1ef0f61db0c82b3f301a1e20c",
    ),
    (
        ROOT / "patches/rust-map-highlight-b465.patch",
        "b32fbf98afb9b6f238cad912f67247f8dc992c71a7e1d70f9a9e60d7c8af891e",
    ),
    (
        ROOT / "patches/rust-map-messages-b465.patch",
        "bcd99fd33404be781e440840c9c55f1b4ccf6708980da5f16e271ffccd954500",
    ),
    (
        ROOT / "patches/rust-map-time-b465.patch",
        "9b79431ca070a51f7779da424399275a8ef8837ec307118f8295a24f70123a8b",
    ),
    (
        ROOT / "patches/rust-save-groups-b465.patch",
        "507d5218c886f30e73fe5b2d3f28e285f88a8be4197ffef20ec10d414b2438de",
    ),
    (
        ROOT / "patches/rust-save-movement-b465.patch",
        "a56ffccad379bf542c4a2ab870bd7e063f548c8855f4d9409d2f55b4e75ee2c0",
    ),
    (
        ROOT / "patches/rust-save-squads-b465.patch",
        "348fb43837ec48046774385c3cb8083ecf427d69b8fa6ef3ea92ca383720b4b3",
    ),
    (
        ROOT / "patches/rust-save-roster-b465.patch",
        "232557aabad378e0d7ef3e43452407cea0e16cb88b7f6b54e0ccf01110fbb1cd",
    ),
    (
        ROOT / "patches/rust-save-vehicle-b465.patch",
        "a814a5ae94cfbc23755ae2a3afa6433fc4aa1937e8cff8c7c7d37bf8eb473b43",
    ),
    (
        ROOT / "patches/rust-save-patrol-b465.patch",
        "76ac04d04a43bf7a90f5b5b5dd8e0e2e291688f3a7c00c760e79ad3d12fdfdab",
    ),
    (
        ROOT / "patches/rust-save-schedule-b465.patch",
        "6e06479c425b44564af6ebfe10c8bb60db306b852ed23b8e581703e3765e44a2",
    ),
    (
        ROOT / "patches/rust-save-sector-b465.patch",
        "d1c04bd90e8f0de668bc074a53754ac4301c1a1ac2e32442568aa2dbb8e47c04",
    ),
    (
        ROOT / "patches/rust-events-standing-b465.patch",
        "f3ac40ea5cddbc598f1afdd6a95c460de5756e28542e9726fbad24d0dff5f0c5",
    ),
    (
        ROOT / "patches/rust-events-notice-b465.patch",
        "e7505c801362f292d85a1f8bf3100ffed422d379a7da18350893cb0322a9ce8e",
    ),
    (
        ROOT / "patches/rust-laptop-inbox-b465.patch",
        "9509db79ede6c0c7a9a3119da1a84a15dec37d3b9f49923115faba7cd809e560",
    ),
    (
        ROOT / "patches/rust-laptop-mail-b465.patch",
        "17e1b008580b7d5493e6960d3845e1d98f07dcfceaeec7319b7e8efccc6cae3c",
    ),
    (
        ROOT / "patches/rust-laptop-letter-b465.patch",
        "fb83ebb2b3dd4e7d9d4fa99187574f2930674fbb2968d21d98ddce699a5759e9",
    ),
    (
        ROOT / "patches/rust-laptop-reader-b465.patch",
        "dd7cf1113de413aac51a4891dbc75ffb3ce74329d702533a8f5149a3158fb8dd",
    ),
    (
        ROOT / "patches/rust-laptop-paper-b465.patch",
        "112c25d6536ef69e11850a4721f5e0d07a4e399a9102751cdbb7886408a09964",
    ),
    (
        ROOT / "patches/rust-laptop-document-b465.patch",
        "a1f53ce68d3e69befc8b983c4d9341c0961b4a71cb74bc6dded8434827f18c74",
    ),
    (
        ROOT / "patches/rust-laptop-catalog-b465.patch",
        "62745a7fbed31393961c3728c90478577ef4ba62e0bb622ff8c2b5991ce22304",
    ),
    (
        ROOT / "patches/rust-laptop-archive-b465.patch",
        "68e6b966dfcab4f7f230890d08a4624de61c6817364f2e234f441075c86a2787",
    ),
    (
        ROOT / "patches/rust-laptop-shelf-b465.patch",
        "91a6c1370e6df0132d101e2fe35241fbd2fb0f0a7152ebb2b4cd853a33063b1f",
    ),
    (
        ROOT / "patches/rust-laptop-post-b465.patch",
        "6cd958f7821ebceadb1b8bd89407fd71ec8d6afa52f3dedf6b8debb21683ea32",
    ),
    (
        ROOT / "patches/rust-laptop-controls-b465.patch",
        "6cd7b243520f4af964fcf3104f67d0dd26541e708ae8ccf95cbbd858af170e7c",
    ),
    (
        ROOT / "patches/rust-laptop-envelope-b465.patch",
        "b0c18d36862a57049fc44d2505dc741b15f860ed4806093dcf41b829305d7917",
    ),
    (
        ROOT / "patches/rust-laptop-folio-b465.patch",
        "034951ea3247602e5efd46727420f1b3287397280d23233e7082a8068142d5ae",
    ),
    (
        ROOT / "patches/rust-laptop-origin-b465.patch",
        "a909331958e5e324b75488c98a564ccd885f72d95e6f920c22b2cfd8a52b26a8",
    ),
    (
        ROOT / "patches/rust-laptop-wrap-b465.patch",
        "6e6f928e95105a6348691e0024272a2950f3952ace134dfee89c2c0812fda623",
    ),
    (
        ROOT / "patches/rust-laptop-trim-b465.patch",
        "890b4ed4b17c6eab2ac632a49c6ca488e1041c299410e012aa4ad22773c976e3",
    ),
    (
        ROOT / "patches/rust-laptop-flow-b465.patch",
        "896d3fa37041a799febf473307051e074b33caa627d15976cba5be168620d017",
    ),
    (
        ROOT / "patches/rust-laptop-paint-b465.patch",
        "26bc288a778669b6089909e300c8d20ac101828d059f8a9f83812753c17665ac",
    ),
    (
        ROOT / "patches/rust-save-route-b465.patch",
        "c48af91294f65ae4882e18cc54768ee8dd173177295ff8b2f3ee2e7f3e63a215",
    ),
    (
        ROOT / "patches/rust-save-scroll-b465.patch",
        "f3897a77ceae65fc962dc7670654e4ec768af87c1fd9a86dc06eec3142597412",
    ),
    (
        ROOT / "patches/rust-save-display-b465.patch",
        "4708c2db71a6ae21343f7e85e728fb859b29ffadfd4df9d6c49a490551b54edf",
    ),
    (
        ROOT / "patches/rust-file-io-b465.patch",
        "e3b253533358f5ce4c483afb3a1c35ff63d93869b680c1369f69805c8a740b98",
    ),
    (
        ROOT / "patches/rust-file-open-b465.patch",
        "a1a03c4895154bbc2aa81f7d68239480b4957385dfa1e0764f4fd4d3a90fe98a",
    ),
    (
        ROOT / "patches/rust-file-query-b465.patch",
        "dabeef055bcaacf51140978395240abef8d680812e71a89324bfa27dde3b712d",
    ),
    (
        ROOT / "patches/rust-file-search-b465.patch",
        "e04cd86e9afc25242f79ec52533238f6b63f3dd547153839d9f23df29f3eb93a",
    ),
    (
        ROOT / "patches/rust-input-ring-b465.patch",
        "298bb72b6666432a509c2f3ff5f15e18ee1203e6aab7f08e7d4888687f52b070",
    ),
    (
        ROOT / "patches/rust-input-keyboard-b465.patch",
        "a6585cde5888508a3786a6a65bb554d69292bac259d9c0cba55ddb58f3b371ae",
    ),
    (
        ROOT / "patches/rust-input-focus-b465.patch",
        "97058bf066050fad8c1bf3e0bf3497599d86e7712e0edf00dae48f5147f05d88",
    ),
    (
        ROOT / "patches/map-message-initialization-b465.patch",
        "42c328b0bac1885c53ee3f45eca3743732748e5389e7847afd6fa5ca413cf75f",
    ),
    (
        ROOT / "patches/rust-map-message-encode-b465.patch",
        "be474427e690abac6e3487e3d4f144624c74cf9aa824d7cd79647b6d5a444c42",
    ),
    (
        ROOT / "patches/rust-input-barrier-b465.patch",
        "0449a3283c4bc7249180a3f5b35f958c1ea2cce3b63cd11aec9bf513cfaee7ed",
    ),
    (
        ROOT / "patches/rust-input-region-b465.patch",
        "eb79b71fc9886f736b6aa5ac6381fe13b7ccd3f48b7f939138bd5ec183d83f5e",
    ),
    (
        ROOT / "patches/rust-input-help-b465.patch",
        "ccfb313325f9bd0943a7bdebfda3d4df642291a9ac6a8d11f92ab114288ada37",
    ),
    (
        ROOT / "patches/rust-input-pick-b465.patch",
        "aaf7578a2ebce7abe3d0a19ff49aac2c1a21ce33df92c523608cae745668ad86",
    ),
    (
        ROOT / "patches/rust-input-registry-b465.patch",
        "b87d2119f6c07a8584fc1fbe8171bc6cf2a23577d53d5b2dfd6ea68705ade743",
    ),
    (
        ROOT / "patches/rust-input-control-b465.patch",
        "ae8bc5c9836d50dcb5c1afa2c798663305f202f1f2f752104625fbf48377d517",
    ),
    (
        ROOT / "patches/rust-input-decor-b465.patch",
        "7e79e5e46d7d2a5eedc241210044761a04415cd7e2623c3309b14844030f384f",
    ),
    (
        ROOT / "patches/rust-input-pictures-b465.patch",
        "b57c0a4349a8e49f8a845e66cc6a8cbd04e5cfc43542000e1745a784d4b6ed37",
    ),
    (
        ROOT / "patches/rust-input-sweep-b465.patch",
        "8f09dc823e34108410491c4c336e5f803332346be787968aa50578a9794de0d0",
    ),
    (
        ROOT / "patches/rust-input-flow-b465.patch",
        "7961bb528c44398d21373149b41fdf84deb189d9d316e6f38ce4b2226ca20f24",
    ),
    (
        ROOT / "patches/rust-input-caption-b465.patch",
        "9f492f6bbd2ddc238054a7d050c6d88e3c873bb3fc0403d032017cbc494845af",
    ),
    (
        ROOT / "patches/rust-input-canvas-b465.patch",
        "1b4a69e8b57542bf11625c89b2dbdf6df3d6ef1f977ff32ce44661da65252b5f",
    ),
    (
        ROOT / "patches/rust-input-style-b465.patch",
        "30c1118fc436a78465ec05b89699498db44b43383eaf54837e5b397e92e7d5da",
    ),
    (
        ROOT / "patches/rust-input-parts-b465.patch",
        "95ff4dd9799b69adbf4813b886f252346d4ed0a1ed0ba8c6f9f5fc631d9392a8",
    ),
    (
        ROOT / "patches/rust-input-coords-b465.patch",
        "d168a357f56a24139b2db44f60bd1eba2ce65094abd97c4c392435773dae0679",
    ),
    (
        ROOT / "patches/rust-input-confine-b465.patch",
        "3feb0e69522dc6ace93e0992c395a7680f5a700c4a6da72e5bad2f3f01949c9c",
    ),
    (
        ROOT / "patches/rust-xml-load-tests-b465.patch",
        "03a11701a0bfe3b97792e284d4e77c5d119e273b07ce58f2a8dab0aac1f33031",
    ),
    (
        ROOT / "patches/rust-video-transfer-b465.patch",
        "5deb546b65b721035f0e11f49e82ec099524125a32a2b4e05d87e691f2c297a6",
    ),
    (
        ROOT / "patches/rust-video-refresh-b465.patch",
        "ab3e0a3cae081d8d16ca83f101a08d469311fe342e097cb76fabf1003b08bfb2",
    ),
    (
        ROOT / "patches/rust-world-scroll-b465.patch",
        "1f06d36e785b136f794e23c478c219677ae6bb64b593a5893de0bfafc9214d4e",
    ),
    (
        ROOT / "patches/rust-scroll-world-flow-b465.patch",
        "26aeab97248049a14991b0a2b4164bc39deb74900643f066ea1a48e0585ec0fd",
    ),
    (
        ROOT / "patches/rust-camera-limits-b465.patch",
        "de7c9c2ac91ea90e3d339749f2d7620639a8fbf57f971065ab9f01f7b6293f2e",
    ),
    (
        ROOT / "patches/rust-isometric-coordinates-b465.patch",
        "f4c5e025228f282ac383f0c9fa62d35e77b48922ff0b9c82a2a11e728915275e",
    ),
    (
        ROOT / "patches/rust-grid-geometry-b465.patch",
        "35f49fc6a571a57e9893b2e8a4046a729b8df5200f8c41855c71a2730ee20df4",
    ),
    (
        ROOT / "patches/xml-input-cleanup-b465.patch",
        "79daa1929aefe7eb46ddcdf1a567fe1b36d916fde19f940e0ec2f48dac9121df",
    ),
    (
        ROOT / "patches/rust-xml-load-b465.patch",
        "4a24ad4fb44abe16526438ebbf546b213c3e435747e9f6e9ee8d1a11dd733c76",
    ),
    (
        ROOT / "patches/rust-xml-post-b465.patch",
        "2ef56f09ca66310217d8646f4b475497c7f389164e66762fb730fd98e5cb8861",
    ),
    (
        ROOT / "patches/rust-xml-language-b465.patch",
        "6abf51cd0d14cc80b2cbdb9b7ad6d28740981cb026d998a8a4c65cb5eb43c6c3",
    ),
    (
        ROOT / "patches/rust-viewport-layout-b465.patch",
        "5df220e3ef6fd48694a88de53a78002185897b2059cad6ccba0ee194377b5c4b",
    ),
    (
        ROOT / "patches/rust-runtime-options-b465.patch",
        "77b50006f4aa1f5e37ca984aa07bfb1cae7f816a2ca748f59adee997438a7100",
    ),
    (
        ROOT / "patches/rust-ini-mount-b465.patch",
        "86372a5907cbb57a825cfd8c70852cdf669c99e9a426e209275bcbd809af7ee3",
    ),
    (
        ROOT / "patches/rust-platform-b465.patch",
        "cbde0678751a244d319e4c3cc74b21bcccad12f09ca1abf8b2e02de1f6efb5c4",
    ),
    (
        ROOT / "patches/rust-platform-main-b465.patch",
        "ace4e5cc4cafa588f5b3c4d27a568a7b991c16e4f649a2d3842834507be42bfb",
    ),
    (
        ROOT / "patches/rust-platform-screen-b465.patch",
        "2715b3bbba4b5b4fc631ef8f06462a46678a94def3b29fe31f6cb26b55cb058d",
    ),
    (
        ROOT / "patches/rust-platform-fade-b465.patch",
        "36f302864681b07cd2ec05fabf3cccc2e9c21045d3d768c5b843fcbfecdd3c2b",
    ),
    (
        ROOT / "patches/rust-platform-loading-b465.patch",
        "eeee3aafc5640fcc7d5e68535f52ff32f8b6d7c1225903f11237aec98b994a0e",
    ),
    (
        ROOT / "patches/rust-platform-render-b465.patch",
        "3f41432d9c01fbfb98d51354589197465328ab5e317130ede0c64dd031ee1937",
    ),
    (
        ROOT / "patches/rust-platform-progress-b465.patch",
        "9d1c84c9f099c9f9a4c026fa4ee0c0c0b60e6a8f67f67ae5e5cbe8045d3145ce",
    ),
    (
        ROOT / "patches/rust-platform-panel-b465.patch",
        "f38f369047a981c1cc2c4eac8d9a99a7808c31695739c844e040e62227bb30c3",
    ),
    (
        ROOT / "patches/rust-platform-menu-b465.patch",
        "549d3e1d1d8b468bc8860cb69ba8c241d8f0ae405997cd1fe0eabad718a23ed3",
    ),
    (
        ROOT / "patches/rust-platform-widgets-b465.patch",
        "7f2e8d6504ff3dd08f516461dd9d74583a03e4a95738918fdb419ae7f05462ae",
    ),
    (
        ROOT / "patches/rust-platform-intro-b465.patch",
        "fc60bfad4b0650c73f9ba1bc8eff9ebe0074a1b7cdea75a33a5ae2629f31573a",
    ),
    (
        ROOT / "patches/rust-platform-splash-b465.patch",
        "ba65480fbef174d23fd9c9cf73d8009c376579f9301c4a5bf76197df092893d7",
    ),
    (
        ROOT / "patches/rust-platform-player-b465.patch",
        "d0cca80dea9c4b6ece5f9760bb8243a037d1a2c9112203a0aef761418d088d86",
    ),
    (
        ROOT / "patches/rust-platform-smkaudio-b465.patch",
        "4aa69b5d64103b7fc2bfe4d32bd8037f0d69fb32a61471fbce4636367ae1f74d",
    ),
    (
        ROOT / "patches/rust-platform-smkplay-b465.patch",
        "d076625cd28743467152661460d195151901447c163ccd9e108a5ed883361da5",
    ),
    (
        ROOT / "patches/rust-surface-smkblit-b465.patch",
        "8ff3b11fe59ede522afa8963cd9f843055360171b8d638b4de73e36cf4f8fb77",
    ),
    (
        ROOT / "patches/rust-platform-bink-b465.patch",
        "dc71771b8952fec8ef61a1432bc2c760abdd241f5977de0ecdf2a02c4b4e5caa",
    ),
    (
        ROOT / "patches/rust-surface-binkblit-b465.patch",
        "491e28c13fc24bba8bd9e544638a7b68fb348b268fff1f6537aa759319cb6f43",
    ),
    (
        ROOT / "patches/rust-audio-media-b465.patch",
        "453eded910d27b30ff4a1574a279e929ffe4194af5d3cdf443ba89988569d6b0",
    ),
    (
        ROOT / "patches/rust-audio-movie-b465.patch",
        "2d7db34928d3475e3db9ffdcceff169db4eee3d8f67684d3f9ab11908988929e",
    ),
    (
        ROOT / "patches/rust-audio-decode-b465.patch",
        "82095832b2af60d3a013f6e16cfea8a3fc7edb81f685013df8ce3cea497077d8",
    ),
    (
        ROOT / "patches/rust-audio-cache-b465.patch",
        "1276ab674f1ef8323da207f0dad06fa3d6f1b2a2bac85eed1f4e0bf6a409b650",
    ),
    (
        ROOT / "patches/rust-audio-voice-b465.patch",
        "df393da43f316844c4082567f12e837e81a8499a9b2f1e522c01d8659d5dcf45",
    ),
    (
        ROOT / "patches/rust-audio-music-b465.patch",
        "e70b7bdb7ae68c60486428093b7f05d5c5445c2f73b8ad7c8e7fbb58af6984c9",
    ),
    (
        ROOT / "patches/rust-audio-playlist-b465.patch",
        "9ec7ddc6b188bb08451f3f77e05940346fa43319fbb47b4d2747699427d145a3",
    ),
    (
        ROOT / "patches/rust-audio-levels-b465.patch",
        "ce2b72a45c10422a11dd3f7f434dc3c09bfbc6b316e6245204b40987ded2cd29",
    ),
    (
        ROOT / "patches/rust-audio-position-b465.patch",
        "065c14e7538d4272bc386b99dda288e90c0e6601bf337e5445b1370baa23f225",
    ),
    (
        ROOT / "patches/rust-save-message-tone-b465.patch",
        "352a627848306457dbd703e80676eea608624e16a3c39cff3f2703e9ac590f3c",
    ),
    (
        ROOT / "patches/rust-audio-ambient-b465.patch",
        "4118d48b415457d3e429f324a359ccae5248cc5ea311d137e050ef2d768d15f0",
    ),
    (
        ROOT / "patches/rust-events-environment-b465.patch",
        "ca8ff9d202d8168ee17f585845092756a9d72a49d39fd81c1a17d50d1d8ffb1b",
    ),
    (
        ROOT / "patches/rust-events-lighting-b465.patch",
        "d3e83d0fda175ec1fb1f0a655149a02724fea857db85f86f0de4d905342f22d2",
    ),
    (
        ROOT / "patches/rust-events-weather-b465.patch",
        "3c2ef87499d0298cd67e4efd6abd60c2ceeb5242947f985e5b07994a688fa7fe",
    ),
    (
        ROOT / "patches/rust-events-forecast-b465.patch",
        "575559a0e13c7b51d5631086e18b43cf8f41f41a935bb1accfb6dcd1cd14e527",
    ),
    (
        ROOT / "patches/rust-events-atmosphere-b465.patch",
        "0cc8fd7dcb11069c9fd354cd22464bae7575af7f21a2cffd14cb79639f0414e5",
    ),
    (
        ROOT / "patches/rust-events-lightning-b465.patch",
        "d7b8f3724cc3239ad2d94f776f0b7d1cbbed67df35070aafbd176930df642b31",
    ),
    (
        ROOT / "patches/rust-palette-tile-light-b465.patch",
        "332b188a52bdaceb58556506838c5b9973ea08115c9d85d8173910e474807aeb",
    ),
    (
        ROOT / "patches/rust-palette-base-light-b465.patch",
        "328a232064ae97a2e2aea8f50dba4e1b8862def04b19950f814e937924993ddc",
    ),
    (
        ROOT / "patches/rust-palette-light-sprite-b465.patch",
        "5889e7dddc3ea91d234415e8fbfe95fd8b3bfbe51da33fed4766368707ee5f04",
    ),
    (
        ROOT / "patches/rust-palette-light-pass-b465.patch",
        "8d16bb8b28233f5fc2efe044e059a00a5905195b025cd8ba6131bdc1ee33b6ed",
    ),
    (
        ROOT / "patches/rust-palette-light-ray-b465.patch",
        "82824b66ccdb6437927b9369e7380ebdf8a75b2b1662b999b6d607bc193110bf",
    ),
    (
        ROOT / "patches/rust-palette-light-template-b465.patch",
        "eec1ba194d8080ba32fc4d449723bdf1e6523602aaa65e2ff22deec68053e4be",
    ),
    (
        ROOT / "patches/rust-palette-light-creation-b465.patch",
        "72351644bb550121649dd337d8a84cc7446575b0c438c65510903de88a05843d",
    ),
    (
        ROOT / "patches/rust-palette-light-path-b465.patch",
        "3881a01df7fa8b3d581411f1fedf1a20bf43adf871503a319003dd0dc63842a2",
    ),
    (
        ROOT / "patches/rust-palette-light-face-b465.patch",
        "ff0a1e99658f256bc699a710d6f660869de5ce0404954885be39db72583aadeb",
    ),
    (
        ROOT / "patches/rust-palette-light-structure-b465.patch",
        "91520d94ca14e16d638e221f3d69770425cb49115c4303c72149863bdc403024",
    ),
    (
        ROOT / "patches/rust-palette-light-tile-b465.patch",
        "18a9a528dca369c032614f58e4dd7dc0be780d9aa834852478a6587cbb792eaa",
    ),
    (
        ROOT / "patches/rust-palette-world-ray-b465.patch",
        "80cb01ea461d31739cc085b7c75c7137ea91703de395e8b082977c0e8c45816e",
    ),
    (
        ROOT / "patches/rust-palette-natural-tile-b465.patch",
        "ede7dd4a74d8f841457d3b36f4798138b8b47d34381b3990779c4f8734ed1a70",
    ),
    (
        ROOT / "patches/rust-palette-light-transfer-b465.patch",
        "8a05d586065482a0906137ae52046abc875c04590c6062e507980639a7353105",
    ),
    (
        ROOT / "patches/rust-palette-wall-pass-b465.patch",
        "79a2bbef18ad36c4a496c68251ee4f53b2c0a78ccde1ee0d8c1dd8bb013431c7",
    ),
    (
        ROOT / "patches/rust-palette-light-color-b465.patch",
        "eb8ff7e635d645df51dde473cbfd098cc6fb44e7a3bd77bca8f788c936dc2af3",
    ),
    (
        ROOT / "patches/rust-palette-shade-bank-b465.patch",
        "3e744740823cea0c585dde42be7ebf39f5387d7418f3cf4dc214aa6a812b2d12",
    ),
    (
        ROOT / "patches/rust-palette-shade-cache-b465.patch",
        "7993fbb288303a556713c5c8e774aa454fb8a6b6c6ba1b30e2f72f27937f9446",
    ),
    (
        ROOT / "patches/rust-palette-rgb-distribution-b465.patch",
        "ed7f121a98ea8381c43e00616f7b0e4ac2a83c90ddaa664ff35dd53cc86bf76c",
    ),
    (
        ROOT / "patches/rust-palette-shade-surfaces-b465.patch",
        "b633cfae9626e61e529734b8edd1151cb6fe0f0a3b40484d1f37ec382b82fabb",
    ),
    (
        ROOT / "patches/rust-palette-object-ownership-b465.patch",
        "2076aacf0e2f1c5f4c75d08d55d9f0f6a1553b0943a00f23dce9e27fe19be695",
    ),
    (
        ROOT / "patches/rust-palette-object-create-b465.patch",
        "a9e5f5209677f9635363831e8d0105003c337e8d586985bfbc43aa4f454dfd63",
    ),
    (
        ROOT / "patches/rust-save-input-b465.patch",
        "6657c999330c4a76de7769a3daaa98fa6f16b4f53a8c9a7e15b6122ed2b2df6f",
    ),
    (
        ROOT / "patches/rust-save-preflight-b465.patch",
        "667c2a87dd5dcefe75e28adf450d441dcb6065ab58832dd742a29f97714eb889",
    ),
    (
        ROOT / "patches/rust-save-options-preflight-b465.patch",
        "2e29ff7c67b425fc221d55fa748da065807c6b651015af64c8d397c8f95677ca",
    ),
    (
        ROOT / "patches/rust-save-semantic-preflight-b465.patch",
        "589229c5c97cbd58f2836486a9f415c9b233885c2bc41880425cb8c1f39a4529",
    ),
    (
        ROOT / "patches/rust-save-tactical-preflight-b465.patch",
        "c63448716e8fcb8740e03e185abc29356e116b2ba36bcc9ae22be776e9f4817a",
    ),
    (
        ROOT / "patches/rust-save-clock-preflight-b465.patch",
        "2cc1e15f4f616676bb19f06906352fc02f5cc3855a4e2ffdc1d1f4ea8f6065cc",
    ),
    (
        ROOT / "patches/rust-save-tactical-team-preflight-b465.patch",
        "3a7183be6eb98045f764ee66be02aedfa7179e57e5e08385d299d641db772803",
    ),
    (
        ROOT / "patches/rust-save-event-preflight-b465.patch",
        "a128cac8299e314c1d3dede65aaee91c4a5b182d99e664295570080f08748990",
    ),
    (
        ROOT / "patches/rust-save-laptop-preflight-b465.patch",
        "a408326b3f53d661c930f757f7eec872b32c423a48023ba79c2e01238b7723ba",
    ),
    (
        ROOT / "patches/rust-save-laptop-span-b465.patch",
        "4c22698771d2bf6f465e0a5f6ca080c834f492fb7299cfa618601d83fb72690b",
    ),
    (
        ROOT / "patches/rust-save-candidate-owner-b465.patch",
        "1dec84dcd170e2d25ba5a14753ebc3ada9a7c8aa617f61bd68e7a6d2cbaff12a",
    ),
    (
        ROOT / "patches/rust-save-inventory-pool-b465.patch",
        "fbe66d2447199a3f85d2fc3052022142d7bba78ab97cf026e8294725510808f9",
    ),
    (
        ROOT / "patches/rust-save-inventory-lbe-b465.patch",
        "903ee129bdcc4ca3e7c8830c29d46082983cfb54ea063526546648c5aa049c68",
    ),
    (
        ROOT / "patches/rust-save-world-item-b465.patch",
        "284c578716815faa584352588f5bb8f65cf3564b89c45b48a24358a2cf279671",
    ),
    (
        ROOT / "patches/rust-save-inventory-metadata-b465.patch",
        "0d18d0c5bf65e0a5132a6fa7c8061eed2588d11a9f2330ed984598c013085e9d",
    ),
    (
        ROOT / "patches/rust-save-inventory-first-modern-b465.patch",
        "5f790fbd7f13d4e595d41a4a702c92ba0428e39fb8e033bc6cb1e975e2d2537a",
    ),
    (
        ROOT / "patches/rust-save-slot-hints-b465.patch",
        "18bbed4f422e31c608f37d682e0885364b1e2375f2e068e0a349a94295a0e0d0",
    ),
    (
        ROOT / "patches/rust-save-slot-navigation-b465.patch",
        "aa0330aa9e674977ec3931d6e274795c6b15c2a5bb931bf83682dbcf9604f82b",
    ),
    (
        ROOT / "patches/rust-save-slot-shortcut-b465.patch",
        "2b228790a62a6e6a987cca7f81b44b8350bf000b94a1263d5dc1f9dd4c7c9834",
    ),
    (
        ROOT / "patches/rust-save-page-turn-b465.patch",
        "4915ca94d1c949d2c99579cbdd1c8f8aa81d8ef456df6f1791a3000a46bd9969",
    ),
    (
        ROOT / "patches/rust-save-slot-layout-b465.patch",
        "ffdb730d39a6bee6abd3010063bdb9dfef288e8e097ed716565460eb0047cb77",
    ),
    (
        ROOT / "patches/rust-save-selection-b465.patch",
        "8e6f4817b19b976497b793e5fc54a0e5c7e2ba9aa1c21a1adbb6f0be57948873",
    ),
    (
        ROOT / "patches/rust-save-event-span-b465.patch",
        "1fb44ec34576b62ba0c8f8218e37f53882e15fabc2592571ab73b9ab1fe96a72",
    ),
    (
        ROOT / "patches/rust-save-fixed-span-b465.patch",
        "9e1dc627b22f6ab2f428967d2d205f2e3d177bbb8defc3a2aac4a20bb1d0d3d7",
    ),
    (
        ROOT / "patches/rust-save-option-source-b465.patch",
        "2aec7afb3911ffb024cacdb7b3e7c8f83d6894fe9cd775aad92136b03aedc3ed",
    ),
    (
        ROOT / "patches/rust-save-load-slot-b465.patch",
        "a74dbb13ec425f281c71517576b203957b07edaa535253f348366aa0ee6a83b6",
    ),
    (
        ROOT / "patches/rust-save-completion-b465.patch",
        "f7b1b1664eacf34ca0858c55a74389fcbbdfa6267d46b13a9adc928457bf9992",
    ),
    (
        ROOT / "patches/rust-save-failure-route-b465.patch",
        "fa0b63a68da512319b7f0a02ade9994d384c079f61a9e069a4db02e4e47ec42c",
    ),
    (
        ROOT / "patches/rust-save-fade-pause-b465.patch",
        "cdec7373ad403e96e51881a6747ebc283b21915c94bdf0aa277bf322ed6bc902",
    ),
    (
        ROOT / "patches/rust-save-quick-load-b465.patch",
        "8bc953498933edef9801368d443e60d57b198a5efc570217d6cb9fd6bdfd4197",
    ),
    (
        ROOT / "patches/dialogue-empty-npc-reply-b465.patch",
        "ff88bd9362d38c90cf1e27a5470de3473cc7c545ed8d4217c21e4d16b8a37cd7",
    ),
    (
        ROOT / "patches/scroll-redraw-b465.patch",
        "bc30782dce77a12457278ed58a339f51d70bb4f20aa605d2c1b89c3cb1e76b7e",
    ),
    (
        ROOT / "patches/scroll-redraw-resources-b465.patch",
        "52352f2e0b94e1cbe97f5e2abea54d82514bf579810ed0d4339552b3b3e1a3ef",
    ),
    (
        ROOT / "patches/dialogue-npc-payload-b465.patch",
        "eac50a0f2328e1d6ef8a01b7052076d5e160ef13bca4706868fe6b28015223df",
    ),
    (
        ROOT / "patches/rust-save-quick-reject-guard-b465.patch",
        "ecfa2fa887b5002dc7abab27e74079792df4b9d14b23754cc1672b3cf2e19a4d",
    ),
    (
        ROOT / "patches/rust-save-header-route-b465.patch",
        "bacfc0fb001663dd7a40c12f8cd99e3efb2b190af2d677497e7e2555a502e2df",
    ),
    (
        ROOT / "patches/rust-save-profile-apply-b465.patch",
        "d53bc16010d9c400f06db3d2b11a85a5d08163c3654cf25bb9671acfca6c4180",
    ),
    (
        ROOT / "patches/rust-save-soldier-slots-b465.patch",
        "7c870372f1c64b0354041b360280aa092dcb77e2dc1017fd260e0b2b9f32f291",
    ),
    (
        ROOT / "patches/rust-save-embedded-files-b465.patch",
        "35ee714d538a3cf39aa277dc3fb48e7b734d730b4f14e7ab18e36b6e3910b1f3",
    ),
    (
        ROOT / "patches/rust-save-map-files-b465.patch",
        "c629e7f539241761ed393de5cdb1ace390df98b62df1c9135556d43e8a83cf02",
    ),
    (
        ROOT / "patches/rust-save-knowledge-b465.patch",
        "94b5e564fc9b9c839cdaaa48e5c8845696852b03938043ad719e10027b74f7f1",
    ),
    (
        ROOT / "patches/rust-save-npc-b465.patch",
        "9cd83ef88a49c5c648c8025daa9a7e6cde25debf87c3e07a03f06e5629b0820c",
    ),
    (
        ROOT / "patches/rust-save-npc-script-b465.patch",
        "da69916ff8e4ff27839c08bf7c3d4f3f7f8b5328f0632e3c88e6081a4a716ebb",
    ),
    (
        ROOT / "patches/rust-save-tables-b465.patch",
        "1de5d5c4a0880754711a15b08773749b7a7ee4511cd78af6bb7caaadc35edc07",
    ),
    (
        ROOT / "patches/rust-save-dealers-b465.patch",
        "c9e5243a269bde7ad36db43b8e1b128cbf093aff0d7b98d7595eed88a80155eb",
    ),
    (
        ROOT / "patches/rust-save-general-b465.patch",
        "51ca9f70b9d0e8119f0a82b58da0a18b0dfa52276b4db1c0dac15ebb06f388b0",
    ),
    (
        ROOT / "patches/rust-save-mines-b465.patch",
        "ff93d84b931358032c250c1280e10aa163aede9cf3a356fd90c30a07ed934b41",
    ),
    (
        ROOT / "patches/rust-save-sections-b465.patch",
        "1a29ec10a39475022d3727cb9f8f0272daaf3255017d462eb1946a61a1e1f90a",
    ),
    (
        ROOT / "patches/rust-save-mine-selection-b465.patch",
        "36a04aa347bc243dbf21d229d4490b7bc61204b92fad5b8e678caeddc4e93233",
    ),
    (
        ROOT / "patches/rust-save-section-selection-b465.patch",
        "90c0ebb9c7d79df3dced43204208a9eba6bc929bb64c8caf9c208efd1cef19b6",
    ),
    (
        ROOT / "patches/rust-save-deliveries-b465.patch",
        "829c5be3e2de0c5e59775c111b889e5df88b9a8782d909aafe9b72791f66ff34",
    ),
    (
        ROOT / "patches/rust-save-campaign-b465.patch",
        "705f4765893d6a3765cfd55ca4c56aac0ccb681a46a438c84ea525c3de697386",
    ),
    (
        ROOT / "patches/rust-save-final-b465.patch",
        "f34acccb484775b9cfcadd5d43f5cf801de75207133c25bbc84db80fb66fe7f7",
    ),
    (
        ROOT / "patches/rust-save-postload-b465.patch",
        "af8cae0cb8d2ae8df4fd8fa25bb6f84c9cf862a3151dcb48ca8124372d58087e",
    ),
    (
        ROOT / "patches/rust-save-world-b465.patch",
        "6493b111f267e8574df0ec2061dbadb2e93b00421069ac376724bfbcf51fcd63",
    ),
    (
        ROOT / "patches/rust-save-pilot-b465.patch",
        "ee56f86bf72c52b883d952035ab9711f3fa1ccd62b867289362feb4909bfc439",
    ),
    (
        ROOT / "patches/rust-save-resume-b465.patch",
        "c3edca0068e44a9c661b9d80ac21b3d25681429751296c6eb6dac1a5dcbcf16a",
    ),
    (
        ROOT / "patches/rust-save-reinforce-b465.patch",
        "9b41521f5df38a309746c4b8ed65e1685bf3f6888ef5c2453a8b746a3e07fee2",
    ),
    (
        ROOT / "patches/rust-save-profile-items-b465.patch",
        "beaa8223802ecfa7fdb0b18b363b531268d92714cdc5a725c590aa4890d68bfe",
    ),
    (
        ROOT / "patches/rust-save-opinions-b465.patch",
        "92cce15ea41f34e7ee988a31865b90c0c14c275781f8462c90d5dcb46d1895b2",
    ),
    (
        ROOT / "patches/rust-save-profile-span-b465.patch",
        "66c53f1419a5418ce301f644f966376ea232c4f9b70fff3e3db6383098d92fa3",
    ),
    (
        ROOT / "patches/rust-save-nested-b465.patch",
        "34b1a8cc82119e370475eff1595850ef3214569c38adb721442ec44e575c07c4",
    ),
    (
        ROOT / "patches/rust-save-soldier-path-b465.patch",
        "28220757fcf28ac408156230f33cd8fa01dbfc613c70f99d8b3393fc99bf0983",
    ),
    (
        ROOT / "patches/rust-save-soldier-span-b465.patch",
        "768b69b315483f2853e38e2bce7bb6ccc8d51bcf08a923f2e558542b4639f4df",
    ),
    (
        ROOT / "patches/rust-save-file-mail-span-b465.patch",
        "30518291bd9536dcb391ee6b0052a03da50c2cd9fd25502b2744ce5adfad6ddd",
    ),
    (
        ROOT / "patches/rust-save-strategic-span-b465.patch",
        "28ecbe0ce0bcb36990e0a55aa8b0229f12886811deb0d56e6ff7d094a9f7d047",
    ),
    (
        ROOT / "patches/rust-save-map-knowledge-b465.patch",
        "1c8777ca6bb58e28fbbe0107478929e3077e93c12e1f114843d51530db4eae28",
    ),
    (
        ROOT / "patches/rust-save-dialogue-b465.patch",
        "2a32daab1c98a31cccaeb3bb7608cf762056787693c3746d3a941270c1b89b92",
    ),
    (
        ROOT / "patches/rust-save-dealer-span-b465.patch",
        "5dbaf6a3b3755ced9d8043afec9e31730522bcc506689e7a3bbeeb42be4fd0a9",
    ),
    (
        ROOT / "patches/rust-save-general-span-b465.patch",
        "ddc2ab3856ecca33c40975bec0d416f763622d19b536f76aa3694c07858fa7dd",
    ),
    (
        ROOT / "patches/rust-save-flight-span-b465.patch",
        "46348202a43150d79e142c8fb40c43e5e7bc3e506f79ef643fd4cb94fb5d4375",
    ),
    (
        ROOT / "patches/rust-save-turn-span-b465.patch",
        "f4f53ed38ade5f3fe6af41fee476a2d9d59be6a3c176323665d84cb7d4c79af0",
    ),
    (
        ROOT / "patches/rust-save-explosion-span-b465.patch",
        "dae5df05aafb9fed367a48dce3279b8878a7463ef8954ed5313da5a007f9a99b",
    ),
    (
        ROOT / "patches/rust-save-strategic-ai-span-b465.patch",
        "177a4d408b306768db65f20d391e830c2a0f589bf9e444e80d098042f0e9a6b8",
    ),
    (
        ROOT / "patches/rust-save-cursor-span-b465.patch",
        "48bd71b3663fe302ae42d30a32fc0f592cc56d2c4431a7cb0aa51a5d99bb6a01",
    ),
    (
        ROOT / "patches/rust-save-backup-span-b465.patch",
        "9f247dbd944475bc14295f4b5a8ac7a35ae1689ac00c93642b59aafc5da75f54",
    ),
    (
        ROOT / "patches/rust-save-delivery-span-b465.patch",
        "6be4df081c8ab0df40d2406ea9ba797bbed05b79c753ce037c5f06158a19254f",
    ),
    (
        ROOT / "patches/rust-save-postal-span-b465.patch",
        "f1b2c36166d94e8ed8286a136f19c775f59f5e136ffd14ce9ab7bcb5a1032220",
    ),
    (
        ROOT / "patches/rust-save-campaign-span-b465.patch",
        "985a06d861e05de0ea78a9aba793d751ec2a55d122645e483ce1443274245134",
    ),
    (
        ROOT / "patches/rust-save-history-span-b465.patch",
        "3fa266d8dd4b9dedb50e5274b26a4e3eeaa1e998d783b67c2c16f61c2927718d",
    ),
    (
        ROOT / "patches/rust-save-division-span-b466.patch",
        "573317813fa0cb59f0b652325e10a13fd2b42487beabdd5101d2012489d50d50",
    ),
    (
        ROOT / "patches/rust-save-militia-span-b467.patch",
        "23d585159230ae263e1b0e4da691bf9b7603008ff4200f482241e1f84e6b14b6",
    ),
    (
        ROOT / "patches/rust-save-rebel-span-b467.patch",
        "be0fbb9489ee9ebe3be9f31a4e1f00f8ca3505aebf5f3008b716c21177566525",
    ),
    (
        ROOT / "patches/rust-save-rebel-events-b467.patch",
        "a4b40b9e9c7b038dc3c94933f9fc8adbc93e4a4985e375cc3b9a4eddf83b03f5",
    ),
    (
        ROOT / "patches/rust-save-pool-span-b467.patch",
        "4b1a47dbe94244616b4615f9671d07da0e2816afa6c191d1a12f69ad129ae916",
    ),
    (
        ROOT / "patches/rust-save-profile-checksum-b467.patch",
        "5fbcfd9cb8163284faeb24745f1b50d6a07c09a300bd841d51032e2e7a8ba56a",
    ),
    (
        ROOT / "patches/rust-save-soldier-body-b467.patch",
        "42a8fba96877aab4a9dddfbcfd821250205bc01eb239e9dd3d2ae0cc1ab43145",
    ),
    (
        ROOT / "patches/rust-save-soldier-target-b467.patch",
        "dbd5aaaa9ffefb5cd2fd823dd9b7bc080b2545d7d314fe7356ca10efb16777dd",
    ),
    (
        ROOT / "patches/rust-save-schedule-replace-b467.patch",
        "760233e58ee8d4f42133806d5dd7a71152f8095448f24378ebe03493e15d9590",
    ),
    (
        ROOT / "patches/rust-save-quote-replace-b467.patch",
        "535f4f25d2981529a3e910ae3f153ddb4ade3fb01ed49f486a65b9f8ae9a7303",
    ),
    (
        ROOT / "patches/rust-save-leave-replace-b467.patch",
        "feba273e7a09f4447909a7206b1cebad11c6933c9406636834998f0e2d49789e",
    ),
    (
        ROOT / "patches/rust-save-dealer-replace-b467.patch",
        "2478849c1456d5af8b4dbb741f5e74eca3c3c27d6bb8d5afe60644109c5489b6",
    ),
    (
        ROOT / "patches/rust-save-physics-replace-b467.patch",
        "5d3574b8b112a68c26e42ba0d719e09c61efb12afac8558b5f0fbfaa53380d30",
    ),
    (
        ROOT / "patches/rust-save-cursor-replace-b467.patch",
        "2335244cec10951324d0e7780afc3e4cae042b8a81e90008b4759e6c59494936",
    ),
    (
        ROOT / "patches/rust-save-garrison-links-b467.patch",
        "c219fbf04bc8d8b2e51183152e6234b2933a9d9552365bb5fa4322e52b2dabe7",
    ),
    (
        ROOT / "patches/rust-save-ai-allocation-b467.patch",
        "f7987ed9aa3fb492c33ed64e39497b55b127e54b69af1d03bb2ad1efac9ae2d3",
    ),
    (
        ROOT / "patches/rust-save-delivery-commit-b467.patch",
        "a2438b4a9148b1a2f8ed944af905cd9a52527111e4a0468e43030492808ff9b2",
    ),
    (
        ROOT / "patches/rust-save-renewal-commit-b467.patch",
        "bfa31e3b6a2a68f76e59641aa654094284f3e9137bf5fea4957ff72c5d8c0c71",
    ),
    (
        ROOT / "patches/rust-save-file-result-b467.patch",
        "40ab3add78f90987ae528c43cf14856e64e60902ccc186b17dfb8968bdac6661",
    ),
    (
        ROOT / "patches/rust-save-file-backend-b467.patch",
        "c65fc55a9ae56e19df5553064601ddab2ff2ec431d319a696f661dbdaaa8e8e1",
    ),
    (
        ROOT / "patches/rust-save-scan-b467.patch",
        "d6a56da5c410c307d54ab686c9517b5f8cf8207cd165f741a2f91a1ea27e04b0",
    ),
    (
        ROOT / "patches/rust-save-read-header-b467.patch",
        "6d5f1b3f2f4100527c82cad124f619852aa89ec22ff6686f281637840b6d5038",
    ),
    (
        ROOT / "patches/rust-save-pool-capture-b467.patch",
        "febc801899015cb0d015e0bfe241e01b9bcbeffea1a6fbd7622ebf9a1ab79e20",
    ),
    (
        ROOT / "patches/rust-save-held-pool-b467.patch",
        "4e043e343b200f42eda6f5f8ab29464f52f5f0d5b9408c649c2508d2805274fd",
    ),
    (ROOT / "patches/rust-save-late-pool-b467.patch", "be72f4fe1bf18b96a76592cc567b47ea88b51d1c0586d079b6ab0eb4ec117d57"),
    (ROOT / "patches/rust-save-page-plan-b467.patch", "b90842823c7a8cc5a27bcf5d2a914f13fd77da891018c20bea157a54e49827a0"),
    (ROOT / "patches/rust-save-pool-read-b467.patch", "9494a35331004e6537b20703716a0b2f3c321007e08e834de94c59869855cb48"),
    (ROOT / "patches/rust-save-pool-write-b467.patch", "69d9ab23341f7eb3a49aff9be928f6010a1d3ae518db87c08f055d8d4fca1579"),
    (ROOT / "patches/rust-save-pool-prefix-b467.patch", "351cce23b80db84be374e061751e0483a383d24a55f26e5d0399db2155c23678"),
    (ROOT / "patches/rust-save-world-io-b467.patch", "1a394a23171c3e8afea72e4406d12e6bc5e5afa0b1edebf85890382daba84493"),
    (ROOT / "patches/rust-save-object-write-b467.patch", "f0dc779ccf3b9221679218a1fbcc0e626282b0f5fc00f10c1d4dcebcc965e83a"),
    (ROOT / "patches/rust-save-object-read-b467.patch", "cc0d4a8181d2a0605c509e67862d0c06f0ecf16cbd1a1ec35888b01d0b91d814"),
    (ROOT / "patches/rust-save-object-spans-b467.patch", "9960f72b18dc8dd3cea75083121a90d7c6f53b3fca597db3e589fc4e24278241"),
    (ROOT / "patches/rust-save-soldier-prefix-b467.patch", "8daba83fccb7377351350f3f39d5623c8fdfe6f12f69dee15c3fdbb4a436cd8c"),
    (ROOT / "patches/rust-save-block-prefix-b467.patch", "9c7d33183f14793e9bc92fd4ccdf069317bf8dfcde3a5fa2de140887591cc64e"),
    (ROOT / "patches/rust-save-context-prefix-b467.patch", "f5961e07a9e1a718f2b6bb5284fc1d397eb49f6f45c6cf6293ef3d5f1b0fa3e9"),
    (ROOT / "patches/rust-save-ai-prefix-b467.patch", "97d298a948fb6f0582e3998e54f4ceb9f6e04757b85163bf0130aae0618aaa56"),
    (ROOT / "patches/rust-save-rebel-prefix-b467.patch", "6ec8bc63f500a907b18ee471e0216c9b26dbf32d5072f2453dc7c4a8f3720eb5"),
    (ROOT / "patches/rust-save-garrison-check-b467.patch", "3e0bc068f31d90c24074262b4284ace213335148dc9e70f0ad9571764343d24c"),
    (ROOT / "patches/rust-save-delivery-check-b467.patch", "0889e15f6ea0943c2f4c4ed370b95b4ed853ee73ed9afb06d7ce23e998d2e713"),
    (ROOT / "patches/rust-save-profile-check-b467.patch", "c4ce153c0c648ffc50e0d7a18600cd535ed8cf626a42679ecdcf9ff3edff3d0f"),
    (ROOT / "patches/rust-save-soldier-target-check-b467.patch", "5858908ee406b235b0f042fa8ab8f0ed7a6bad061df40364e3ccb01a5d034907"),
    (ROOT / "patches/rust-save-soldier-plan-b467.patch", "5ff27d57c539e1e36d5e8e53af92622c0dd45343859447a82f2c383e80b439fc"),
    (ROOT / "patches/rust-save-profile-plan-b467.patch", "79e7daaf66b84bf6d3c34787a518d77307223766800be4882210e13fc2281346"),
    (ROOT / "patches/rust-save-embedded-plan-b467.patch", "e3ca31295663e5e11cf135a422604e88dba54ac92d14dce307951dbb5d8743c8"),
    (ROOT / "patches/rust-save-laptop-check-b467.patch", "34aa6489bccfa903adb25c01a2dadd8b3d897eaf1f403c3cf09bfa3de80eff49"),
    (ROOT / "patches/rust-save-prefix-spans-b467.patch", "da8a1ba568ca2866fa41859af9919731a1b17eaf6bf276c23f79d3cc85841bf8"),
    (ROOT / "patches/rust-save-load-options-b467.patch", "1a23ced0f4df3c177d16561c9ae06f54fb21c38daea74b7abc067be17aefbc47"),
    (ROOT / "patches/rust-save-team-plan-b467.patch", "8734b6c32476a22e7d500314869f43ffbee768f3f516e0cc6018c3132bd71108"),
    (ROOT / "patches/rust-save-general-decisions-b467.patch", "c506c2125042cb4ba35991b12e01bfcb0d5331d03738a25f98acf92d59d19a4f"),
    (ROOT / "patches/rust-save-dealer-decisions-b467.patch", "07e20f4f10fe23a6ac2c03ea398a40808cc0506a550abb3021d02ee5898bc81a"),
    (ROOT / "patches/rust-save-table-decisions-b467.patch", "483124a7ca7fb3e4f7fc29ea97faaf957e88679bb5f95e04c6b75de0102cfd39"),
    (ROOT / "patches/rust-save-quote-decisions-b467.patch", "bd61904395359f55e1ebaba39a297126da3b240e517b40ed6a1536539af05122"),
    (ROOT / "patches/rust-save-knowledge-decisions-b467.patch", "8d164efff3a871a4d561341e756c20d547e094b8540944bcc55c770778f4c308"),
    (ROOT / "patches/rust-save-sector-decisions-b467.patch", "a5996b60d7a1b3617852187dbcf072af64cf79839e65ba327e4adb7f5371b9ce"),
    (ROOT / "patches/rust-save-schedule-decisions-b467.patch", "9ab9749cd65b3247068de8f43af1ac936cc2b03e2db72f38e7cc8630f494168b"),
    (ROOT / "patches/rust-save-section-decisions-b467.patch", "174c157d97923f6590dc0b83e6f78962dee5440e87c6626405966ca4e8339ae5"),
    (ROOT / "patches/rust-save-mine-decisions-b467.patch", "c27cd17a3cc32d0219dfa87416ad45f7f6ae88cfd0630f457c83fe7d3ab20029"),
    (ROOT / "patches/rust-save-transfer-decisions-b467.patch", "fe9d7b219c19f7a528fd362d39b740b9085e61bab1094bff3034edeef693f191"),
    (ROOT / "patches/rust-save-campaign-decisions-b467.patch", "dc4aea419ca41eb163becda0a6e9b2c552d14c880bb55592959a842a175efeb6"),
    (ROOT / "patches/rust-save-final-decisions-b467.patch", "31e27b6a3a4d20f947e0cb563e84aa5e055276bcb93c0953c8de87db23769fe3"),
    (ROOT / "patches/rust-save-postload-decisions-b467.patch", "87babc1839413ac21c9fc1149e0f02720537be1301f810591fd9552ac078e274"),
    (ROOT / "patches/rust-save-world-decisions-b467.patch", "52a7a94d7db0d9dddaa264e88aed1520e8c08c65aead26b3a26236aaca96a911"),
    (ROOT / "patches/rust-save-pilot-decisions-b467.patch", "6757cb615908131c3980a657be92c83ce01ab24d122be98fd8845aceb9c7688a"),
    (ROOT / "patches/rust-save-resume-decisions-b467.patch", "ed9ecffe4837a97607fd46fe2b17f365e1c5e9c8f5f44f2d314852031fcb8a61"),
    (ROOT / "patches/rust-save-reinforce-decisions-b467.patch", "285fac9aaae3270738eb4f9679ff97138c9130840302da80f5c871272a921548"),
    (ROOT / "patches/rust-save-world-entry-b467.patch", "eb03984d46cbf074c6ef67f0c9983ff3806e4a95c23bee4ff5b3aa6c90772ca9"),
    (ROOT / "patches/rust-save-pool-selection-b467.patch", "ce4dadb5f83696895c65898749a25ba5c739cfc841fde9cf723f52960e9a67b5"),
    (ROOT / "patches/rust-save-preflight-chain-b467.patch", "02ddb969bd5016051f2cb40c0d2bb7ffa70927a296f3e89403e6da1c7b9428b0"),
    (ROOT / "patches/rust-save-preflight-prefix-b467.patch", "06a9804e9c11830ec929c907588cdee76793f9f0422ee3e159ea1c027ea15f1b"),
    (ROOT / "patches/rust-save-preflight-gate-b467.patch", "791e52390e8068b9c5ecfbe7a305773692b9d623b66b2307edcd2b25d91bed1f"),
    (ROOT / "patches/rust-save-preflight-header-b467.patch", "367c4ea1793f9fa8fca721e2521e378296767b1198746d4e3455695d13f9eed6"),
    (ROOT / "patches/rust-save-preflight-input-b467.patch", "812d84ac38b4c59d2389ca710a0210b8e82126d6eb0e7c50d32b332f28c1cbce"),
    (ROOT / "patches/rust-save-preflight-slot-b467.patch", "6c8546d34c8a106aae8c5364aa0da7b87bdfcdb742ed3f778136719fc9fcf2aa"),
    (ROOT / "patches/rust-save-preflight-handoff-b467.patch", "836ca580356a317f7fc638456c1c5fba1768ca857328feecee145efaf8b8782e"),
    (ROOT / "patches/rust-save-pool-route-b467.patch", "5dc3e719266c5dc42fc84b93d0e2312f058458b55ee61bccffedf77e6a5b400c"),
    (ROOT / "patches/rust-save-world-teardown-b467.patch", "a20c2cd608acadb9318e045433a6192c1da8f3cda7fed47116ad670d0b65f76d"),
    (ROOT / "patches/rust-save-inventory-init-b467.patch", "82afbc0737b158a7b1b5fbe4de61c2fd46e3fdf45453133e778cec77d594822f"),
    (ROOT / "patches/rust-save-tactical-clock-b467.patch", "68d507879c93d242f57be54d331ef65cbc5c42966a5e0ab186b6b0a56efbc4f8"),
    (ROOT / "patches/rust-save-event-prefix-b467.patch", "b4aaf1b2310f42277dea31924c643a9db3aa0dca61c1a707e49a15b4d5be8830"),
    (ROOT / "patches/rust-save-soldier-mail-b467.patch", "7c5ebc736a5e521880fe26b5334dcf782bf1fec17fecc104a0cae9030d7b179d"),
    (ROOT / "patches/rust-save-group-maps-b467.patch", "65a5946dd89d3cfbe8baa48356a2d7d462b62d66aa10d267fc871e835b5b6d64"),
    (ROOT / "patches/rust-save-quest-npc-b467.patch", "7a46675ba5b3c34189c384043f3712c0b9a40bb5981ec40d182ed2af1be1118c"),
    (ROOT / "patches/rust-save-key-mines-b467.patch", "aca51757f939c292b0cfc1292c8fcbc56cf47d9e0faff7e1c9cfceaf50e368d7"),
    (ROOT / "patches/rust-save-section-final-b467.patch", "0087d299a7eece7a9454f0a6348fb1198591eecce7670af8ea58b6a7feb8df9c"),
    (ROOT / "patches/rust-save-load-return-b467.patch", "3f65f9d8b488fb88d690fde8bd37ef76ad17212c833141cd82f07d3da8c337b7"),
    (ROOT / "patches/rust-save-entry-b467.patch", "f02fda82895c4319d3702685745748bf5dff4f122cf3817893e9cee08ab9e54e"),
    (ROOT / "patches/rust-save-header-state-b467.patch", "ed7ac4c1d483db3fa72368d02146d990783091b0115740413f8f587bb18189fc"),
    (ROOT / "patches/rust-save-description-b467.patch", "bdf7ec5a0d16c4afbf29822cfaed2765d608d088f17af59a467b730bd25cfb1e"),
    (ROOT / "patches/rust-save-header-sector-b467.patch", "f5d7790b470f0985e4954ea6d1da0f642db77bcac2fa9d62c718dc0193ceddba"),
    (ROOT / "patches/rust-save-return-b467.patch", "cf4729678677cbb41378de5e8f237a745f1585c838ecdceb61d1a50ed538864c"),
    (ROOT / "patches/rust-save-pause-b467.patch", "684f6d82adff38cd9bfb031262660fd8bff51b227958540a133b40348fedc32b"),
    (ROOT / "patches/rust-save-writer-tail-b467.patch", "2140956d3638fce48b3029208ff334c289f6cd2047f9fb792972be37f50b4176"),
    (ROOT / "patches/rust-save-writer-campaign-b467.patch", "07a1da22e2a321602cd2e5a6b34c268e4f15380a836d6c1e73a5f675ce24af71"),
    (ROOT / "patches/rust-save-writer-postal-b467.patch", "ad6ec0cd8ca7dfbd0857410e579bc7a771c1da2ac5601fd2c6554dd7199aa294"),
    (ROOT / "patches/rust-save-writer-combat-b467.patch", "dfa42f56c8b82e7b8cb21abf625f416f37281747970ca6ae565b2c4c003a5249"),
    (ROOT / "patches/rust-save-writer-militia-b467.patch", "0250defc4af9b8031b49c7d4166a4330fb5cb1c70ffbd2bf5a25192421b5c751"),
    (ROOT / "patches/rust-save-writer-quest-b467.patch", "135960c1c8336c6113fb62030dee9a31c29e2af564154d301e8f0ad751f9f666"),
    (ROOT / "patches/rust-save-writer-laptop-b467.patch", "ded38c9bd11397d07ac73ccec110274321f50b6d7863c4f1c5abfa9da364d1cd"),
    (ROOT / "patches/ui-stance-stall-b467.patch", "228737eed5d6e5b04c0277ba33a9d98c324bcbeaa1209c71fae58f1c88d7fcdc"),
    (ROOT / "patches/rust-save-writer-prefix-b467.patch", "7006c877bfc03938ee56769dc18384c9055ac81092eba079d9aba0edbcda826b"),
    (ROOT / "patches/rust-save-writer-fixed-b467.patch", "7111e78a7cfee74351ab2142a9665f5698cd9c8b3c8f24c17b8558f473cce9a1"),
    (ROOT / "patches/rust-save-writer-tables-b467.patch", "f0e18f0138bac5b3de11342068ec7e11b075c0a6c54c0877005ed65eb8190f84"),
    (ROOT / "patches/rust-save-writer-dealer-b467.patch", "9d3700c0800951ba42ff6b686d9132a317165923b1a2b968c43e4ca2bd23d352"),
    (ROOT / "patches/rust-save-writer-flight-b467.patch", "da82c065c9e3d9be5e84d2130bf4320d73138d2caa5daf08d3f64d1f6a811efa"),
    (ROOT / "patches/rust-save-writer-explosion-b467.patch", "3b8aa1e3e01862459d0c7984650bbadcb74c700374026ee143e3e8d9b41f7bf1"),
    (ROOT / "patches/rust-save-writer-turn-b467.patch", "99a0b11ea1374e0930a02f5c94c8bfdd47e9c679ff92c947539e933cf7a5a7c1"),
    (ROOT / "patches/rust-save-writer-ai-b467.patch", "8e16e269c0312ee944d66359c5ca9daa2c5e81a5a1123bd4ba880226898361d3"),
    (ROOT / "patches/rust-save-writer-leave-b467.patch", "a69e510f5483e4d27a56f0d0a537d67f7cc56b49f78c5dde035a7c723570df64"),
    (ROOT / "patches/rust-save-writer-shipping-b467.patch", "152aac542786b9d074c18cad614f0a74d9ac6ffa0c9523bd0b7789cd69b664b9"),
    (ROOT / "patches/rust-save-writer-quotes-b467.patch", "8ccb96f0c9499e2a13d8dfb487c088645edbf18b72c6f61f8105fa59f2a591c2"),
    (ROOT / "patches/rust-save-writer-schedule-b467.patch", "1b335d82716411dbe2c11da16225368b7e5a70fae9571ff7142ac5279e69fba1"),
    (ROOT / "patches/rust-save-writer-vehicle-b467.patch", "70053fb3c3fe60911ec4292eec358cdae118debdaff63ce4cb496ab3d844264c"),
    (ROOT / "patches/rust-save-writer-cursor-b467.patch", "c85c5b486ab4967cda0ae3edb1ed1b6e36ddeae8b619f02d9ffe33a5752acb62"),
    (ROOT / "patches/rust-save-writer-campaign-tables-b467.patch", "f4d97db5bf970f698371bbddfdcd0b6ae96e59fa587f9a252729413fd6bd1f36"),
    (ROOT / "patches/rust-save-writer-stats-b467.patch", "b7e12ebfa49acf4047d2c4ddea471cf599bd8abc3644338834767b432b699eaa"),
    (ROOT / "patches/rust-save-writer-history-b467.patch", "2deb8074e8c62c86f3646bb6009eaf2d9a8951b032cfeadc6c8b290103b0dd53"),
    (ROOT / "patches/rust-save-writer-asd-militia-b467.patch", "29d299ab73aa134eeff52e6d9a9c854b5739045a1d42647aa1d1053ca94781fb"),
    (ROOT / "patches/rust-save-writer-rebel-b467.patch", "aa1d4f333b592e5ff5752470c2e41a03372545856a945d730dbc1ea539671d68"),
    (ROOT / "patches/rust-save-writer-general-b467.patch", "c51c087fc9e4e3dfd3bb73007b49a892b82d067cea2926eb1be855cfda3d5fc6"),
    (ROOT / "patches/rust-save-writer-mines-b467.patch", "f98a398973aa645e9e779d6d1461edcd3b0370330546324c3b2f7027c0e22cb0"),
    (ROOT / "patches/rust-save-writer-patrol-b467.patch", "d44b464f9c1ee4a55af6ef96a6f113aeb7763e6f62e514a56778e2f80f412b6e"),
    (ROOT / "patches/rust-save-writer-movement-b467.patch", "8fa9b6dc3c8fb58635821ac2b6f4f40a6c4e3c77452e42391752be77dceee26c"),
    (ROOT / "patches/rust-save-writer-sector-b467.patch", "c907b23f11088f3a33f86f68d83d8047eec228618f2612172a66297b329e05aa"),
    (ROOT / "patches/rust-save-writer-knowledge-b467.patch", "b1402844a57092cf409cd27e3814b45777640fbdb846240e84b907f962c2cc41"),
    (ROOT / "patches/rust-save-writer-opponent-b467.patch", "905082b7aa7a86f35500118de21753b6b1c6502afce58968f7153ae1781e5a43"),
    (ROOT / "patches/rust-save-writer-message-b467.patch", "e3f0e6e1d9e58468d4feb994a28d9eab0de0702cb8f0c59726c0ffc15f7742e8"),
    (ROOT / "patches/rust-save-writer-embedded-b467.patch", "ecc93dd70bcfa8c7325e650dac47602517c19d0853e769babd0356b8d2747d2b"),
    (ROOT / "patches/rust-save-writer-map-temp-b467.patch", "f694631d9bf768889ebd9373c803afe7fdc9443641225a4067e3391063bb1b51"),
    (ROOT / "patches/rust-save-writer-mercs-b467.patch", "4804242a44a64620f3fc891351da2e30c63a452fe09aa328d99694dc8a427da2"),
    (ROOT / "patches/rust-save-load-blocks-b467.patch", "a9b935422cd5b70606578bfe926dcc56bccbe62390b7a889fa2004c6066397eb"),
    (ROOT / "patches/rust-save-load-campaign-b467.patch", "f1cf2031581fbe99b3b0b3000fb5d7d831f650b5925f3ae661acef99e6d8f507"),
    (ROOT / "patches/rust-save-load-combat-b467.patch", "d19f98609f40fe7c0ad9420e2b82d386e397c1772b0d6308f7add50914864cdc"),
    (ROOT / "patches/rust-save-load-strategic-b467.patch", "f7dc6b05d1ee4780f84761d34c452bbb056b93f4bc47ea1b378e0130537e430d"),
    (ROOT / "patches/rust-save-load-groups-b467.patch", "290c8aac26d13ef438c3935210d863ca187154bf89c07a8c421d3b1fec797190"),
    (ROOT / "patches/rust-save-load-paths-b467.patch", "0fd002f87f013e435411a6a9991315820214651c91e1d6338157b365ca83ad7f"),
    (ROOT / "patches/rust-save-load-delivery-b467.patch", "47673a0542c65b6d7a18ddda7ac96a28dd735a15b94e96f5ffcb4ccdd51f0cd2"),
    (ROOT / "patches/rust-save-load-quotes-b467.patch", "c488d8b3ce9b1c310f653c91cba4274f7c74646904168f698a978bb6dc493fba"),
    (ROOT / "patches/rust-save-load-history-b467.patch", "22d8d32c7cde55f9d4f5a9da7130344aa297b7bfa7f6ba462fdd055c3dbbd5b7"),
    (ROOT / "patches/rust-save-load-missions-b467.patch", "ddee2002aeff67a418036f65b005a380431480a686c3b6d5ffcd332869f484e1"),
    (ROOT / "patches/rust-save-load-mapstate-b467.patch", "81f6a250e6e58509215140635f8ba6ea29f4a88e02e42d99678f74847c191b5e"),
    (ROOT / "patches/rust-save-load-dealers-b467.patch", "0c33531d739c46a2d7aa422fc9e45dc400c2033bf14222e9586e572a3a6d9b24"),
    (ROOT / "patches/rust-save-load-object-shells-b467.patch", "bd055f8d2c5be77e307dbddce2da0e7b56add519e69c47459b6c641d2e84f365"),
    (ROOT / "patches/rust-save-load-profile-table-b467.patch", "63a1f4abd7236d45ac0559d22b20021224d8c748112ad79d0a2de3640246fe82"),
    (ROOT / "patches/rust-save-load-prefix-blocks-b467.patch", "44f484cd613e923a760649555100b612dfedb1386e39c592a0193fa5c2494692"),
    (ROOT / "patches/rust-save-load-soldier-table-b467.patch", "1ad49d4f18a71ee00befebda4bfaff5c289a3f749e773fe5f3c5094c9057bbf1"),
    (ROOT / "patches/rust-save-load-embedded-mail-b467.patch", "dbf98fc082b1789c0c2033bb09cd30a0e1659a2f0a4cf677499edd7121097d0d"),
    (ROOT / "patches/rust-save-map-effects-b467.patch", "d4b6f343f2041676c9ed62a1bd859f0350bcb94268993609586822deadae8b68"),
    (ROOT / "patches/rust-save-map-transfers-b467.patch", "2b1d02723588f248f7f7647414769e59055beb0d1e1558da7bf5b1593bd9515c"),
    (ROOT / "patches/rust-save-map-items-b467.patch", "414e05f8e9493286aaa64bf237f7f69a3efcf9ea28b1d3759c336cfab5da2d0d"),
    (ROOT / "patches/rust-save-map-doors-b467.patch", "134b0e2c2fd12f99c2c385fc116e03092599df42ef9c51887dd6622cec581c08"),
    (ROOT / "patches/rust-save-map-corpses-b468.patch", "eef98d16c647e1e9db416670c6a7fa3a7e1ace2524e5bcf688b502d9630510d6"),
    (ROOT / "patches/rust-save-map-revealed-b469.patch", "eee36fc8495dd5c973f8ffd52ae5216470aa8076ec3ceb618508ffb4f4766752"),
    (ROOT / "patches/rust-save-map-cache-b470.patch", "7c98966fc734ba487e3941ef6b5d30876319f6f6aa0d1422703738343192a036"),
    (ROOT / "patches/rust-save-map-apply-b471.patch", "506a38ac83d162f719a9155c167d2d7382e3bd1182eab5b75ac6e8b2f7f628aa"),
    (ROOT / "patches/rust-save-map-record-b472.patch", "633df058dd2966ba3b236cc4b16382a4dead908374e3dc3a77f02ab543c975cc"),
    (ROOT / "patches/rust-save-map-rewrite-b473.patch", "2d2f283c3bbf5d01602ea09f715297237501f0a7d773e0c67e7d897687b440a5"),
    (ROOT / "patches/rust-save-map-replay-b474.patch", "8c5780efbb7c840e64045004dc64566b3c510b1c42cac6182c3d4eaab2325e98"),
    (ROOT / "patches/rust-save-sector-flow-b475.patch", "31b00f1918125e261ea5383d6233a8e7920219d3a22f633e5a9611c1b8df3585"),
    (ROOT / "patches/rust-save-world-store-b476.patch", "da4bf09c60613ec87d35044c4deafc59572912c3f0cac06f1db9e8da51c0c16e"),
    (ROOT / "patches/rust-save-world-bombs-b477.patch", "c07bd3b00f5236e20eed2f0fdfd492c571eec18d79c7d4d3a04fa630a4c6adff"),
    (ROOT / "patches/rust-save-world-slots-b478.patch", "a2e87c38d51a1b5dc2553a063faa964ee28e761b933d589089556739e7cb224f"),
    (ROOT / "patches/rust-save-sector-transfer-b479.patch", "fbfee49a8b9d3fe212259c6fab20e2cd268b4fab9f19beb470cc83be772a1bb1"),
    (ROOT / "patches/rust-save-npc-temp-b480.patch", "de13146fb4b0aea4e077f080d0081a32b51285ae3cc047a2d771401c1e09b3ec"),
    (ROOT / "patches/rust-save-world-map-b481.patch", "3893892ab1b5def05ccf8fcaa5bdb25ea4391b76def5e700429a69839ed234dc"),
    (ROOT / "patches/rust-save-pool-query-b482.patch", "fa1acef164584ed75b8b13464e291c11aea0b0e2fbd63bc14e47b10e8d1491e3"),
    (ROOT / "patches/rust-save-pool-access-b483.patch", "db754653cb14d78d8b21efefd30d2d9f28e69242e87556416bbbd85f89d2c9b5"),
    (ROOT / "patches/rust-save-pool-visibility-b484.patch", "048df7194c56bfd1d885e74bdc19ffc334c3a7dd38d27522d35e6339fad173e8"),
    (ROOT / "patches/rust-save-pool-locator-b485.patch", "fca610fb88e29f3c68fa20298ef7026d022e59d7cc7dafad5abd772c05e40f48"),
    (ROOT / "patches/rust-save-pool-graphic-b486.patch", "ad77787bed33840c33c4ab80f9286510138615c8e28860c5fd4068dab58febc5"),
    (ROOT / "patches/rust-save-pool-move-b487.patch", "40ca3d26b9e939b07c116216e2ca525c5fb8c381ff12c58b3bcd9e003fd0a95c"),
    (ROOT / "patches/rust-save-pool-insert-b488.patch", "5701d33f78c060cd177ad4f1dfa18f5b36551cb1a432b7f10852992f3fff1448"),
    (ROOT / "patches/rust-save-world-map-load-b489.patch", "7e8ce4fbe219f65a29fd1be4e40a953f477bfa18d7243fa1f3fc35705acc2791"),
    (ROOT / "patches/rust-save-map-nested-b490.patch", "5c1d94f1cc128827cdc375aeeb12f8b784edb3bd07a24fc7fb423bc9d4f7efa9"),
    (ROOT / "patches/rust-save-map-placement-b491.patch", "f129ee2d4164e4a358c0eb8b42df827acccec56a1025f59eb372cc3e367ad05f"),
    (ROOT / "patches/rust-save-placement-order-b492.patch", "dd40b4531310165c69ee5fc116db5d39121e787525fef37c67d65ac1c07caefd"),
    (ROOT / "patches/rust-save-placement-links-b493.patch", "efe3411319555f62cb7d4d63a5c2714a7acd4c84bbb35d27e2bef7e64dee9076"),
    (ROOT / "patches/rust-save-preserved-count-b494.patch", "29830d69a789b1bd7460f600fa4f7c0cebbdafb84b3faaafaec4eb22fed80bf1"),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command: list[str], *, cwd: Path, environment=None, stdout=None) -> None:
    subprocess.run(command, cwd=cwd, env=environment, stdout=stdout, check=True)


def git_environment() -> dict[str, str]:
    environment = dict(os.environ)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        environment.pop(name, None)
    environment.update(
        GIT_NO_LAZY_FETCH="1",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_OPTIONAL_LOCKS="0",
    )
    return environment


def verify_inputs(base_repo: Path) -> None:
    commit = subprocess.run(
        ["git", "cat-file", "-e", f"{CPP_COMMIT}^{{commit}}"],
        cwd=base_repo,
        env=git_environment(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if commit.returncode != 0:
        raise SystemExit(f"base repository does not contain C++ {CPP_COMMIT}")
    for path, expected in PATCHES:
        actual = sha256(path)
        if actual != expected:
            raise RuntimeError(f"unexpected SHA-256 for {path}: {actual}")


def git_output(command: list[str], *, cwd: Path, input_bytes=None) -> bytes:
    result = subprocess.run(
        command,
        cwd=cwd,
        env=git_environment(),
        input=input_bytes,
        stdout=subprocess.PIPE,
        check=True,
    )
    return result.stdout


def export_source(base_repo: Path, destination: Path) -> None:
    listing = git_output(
        ["git", "ls-tree", "-r", "-z", CPP_COMMIT, "--", *SOURCE_PATHS],
        cwd=base_repo,
    )
    records = []
    names = set()
    for record in listing.split(b"\0"):
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, kind, object_id = metadata.split()
        relative = PurePosixPath(os.fsdecode(raw_name))
        if (
            kind != b"blob"
            or mode not in (b"100644", b"100755")
            or relative.is_absolute()
            or ".." in relative.parts
            or not relative.parts
            or relative.parts[0] not in SOURCE_PATHS
            or relative in names
        ):
            raise RuntimeError(f"unexpected Git tree entry: {record!r}")
        names.add(relative)
        records.append((mode, object_id, relative))

    objects = git_output(
        ["git", "cat-file", "--batch"],
        cwd=base_repo,
        input_bytes=b"".join(object_id + b"\n" for _, object_id, _ in records),
    )
    cursor = 0
    for mode, expected_id, relative in records:
        header_end = objects.index(b"\n", cursor)
        object_id, kind, raw_size = objects[cursor:header_end].split()
        size = int(raw_size)
        data_start = header_end + 1
        data_end = data_start + size
        data = objects[data_start:data_end]
        if data_end >= len(objects) or objects[data_end] != 10:
            raise RuntimeError(f"truncated Git object for {relative}")
        cursor = data_end + 1
        git_id = hashlib.sha1(
            b"blob " + str(size).encode() + b"\0" + data,
            usedforsecurity=False,
        ).hexdigest().encode()
        if (object_id, kind, git_id) != (expected_id, b"blob", expected_id):
            raise RuntimeError(f"unexpected Git object for {relative}")
        target = destination.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o755 if mode == b"100755" else 0o644)
    if cursor != len(objects):
        raise RuntimeError("unexpected trailing Git object data")


def apply_patches(source: Path) -> None:
    environment = git_environment()
    environment["GIT_CEILING_DIRECTORIES"] = str(source.parent)
    base = [
        "git",
        "-c",
        "core.whitespace=cr-at-eol",
        "apply",
        "--no-index",
        "--whitespace=error-all",
    ]
    for path, _ in PATCHES:
        run([*base, "--check", str(path)], cwd=source, environment=environment)
        run([*base, str(path)], cwd=source, environment=environment)


def tree_state(source: Path) -> tuple[int, str]:
    files = sorted(
        (path for path in source.rglob("*") if path.is_file()),
        key=lambda path: os.fsencode(path.relative_to(source).as_posix()),
    )
    digest = hashlib.sha256()
    for path in files:
        mode = b"100755" if path.stat().st_mode & 0o111 else b"100644"
        relative = os.fsencode(path.relative_to(source).as_posix())
        content = sha256(path).encode()
        # Modes and raw file bytes belong to the accepted source identity.
        digest.update(mode + b" " + content + b"  " + relative + b"\0")
    return len(files), digest.hexdigest()


def publish(source: Path, output: Path) -> None:
    # A path created after preflight must never be replaced by review output.
    renameat2 = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if renameat2 is None:
        raise RuntimeError(
            "renameat2 is required to publish without replacing an existing path"
        )
    renameat2.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    renameat2.restype = ctypes.c_int
    if renameat2(-100, os.fsencode(source), -100, os.fsencode(output), 1) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), output)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-repo",
        required=True,
        type=Path,
        help="local Git repository containing the pinned C++ commit",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="new directory that will receive the integrated engine source",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    base_repo = args.base_repo.resolve(strict=True)
    requested_output = args.output.expanduser()
    if not requested_output.is_absolute():
        requested_output = Path.cwd() / requested_output
    output = requested_output.parent.resolve() / requested_output.name
    if os.path.lexists(output):
        raise SystemExit(f"output must not exist: {output}")
    verify_inputs(base_repo)
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".p710-engine-", dir=output.parent) as name:
        temporary = Path(name)
        source = temporary / "engine-source"
        source.mkdir()
        export_source(base_repo, source)
        base_count, base_digest = tree_state(source)
        if (base_count, base_digest) != (
            EXPECTED_BASE_FILE_COUNT,
            EXPECTED_BASE_TREE_SHA256,
        ):
            raise RuntimeError(
                f"unexpected C++ source tree: {base_count} files, SHA-256 {base_digest}"
            )
        apply_patches(source)
        count, digest = tree_state(source)
        if (count, digest) != (EXPECTED_FILE_COUNT, EXPECTED_TREE_SHA256):
            raise RuntimeError(
                f"unexpected integrated source tree: {count} files, SHA-256 {digest}"
            )
        publish(source, output)

    print(f"Prepared {count} files from C++ {CPP_COMMIT}.")
    print(f"{digest}  integrated source tree")
    for path, digest in PATCHES:
        print(f"{digest}  {path.relative_to(ROOT)}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None
