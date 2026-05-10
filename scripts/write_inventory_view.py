from pathlib import Path
BASE = Path("G:/Other computers/My Computer/Claude-projects/Project-Zenith2/frontend/src/views")
(BASE / "Inventory.vue").write_text(open("G:/Other computers/My Computer/Claude-projects/Project-Zenith2/scripts/_inventory_content.txt", encoding="utf-8").read(), encoding="utf-8")
print("Inventory.vue written")
