"""Generate a static local demo snapshot; never publish developer to checkout."""
import json
from pathlib import Path
from urano.commercial_catalog import PLANS, VERSION

data = {"version": VERSION, "plans": [p.public() for p in PLANS.values() if not p.invite_only],
        "developer": {"name": "Developer", "storage_bytes": PLANS["developer"].storage_bytes,
                      "push_limit": None, "stage_limit": 30, "invite_only": True}}
Path(__file__).with_name("catalogue.js").write_text("window.MontaraCatalogue = "+json.dumps(data)+";\n")
