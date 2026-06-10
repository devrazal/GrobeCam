"""
Fix all QGroupBox inline stylesheets in controls_panel.py.
The bug: 'padding: 8px' causes the group title to render ON TOP of content.
Fix:     Use 'padding-top: 14px' with explicit left/right/bottom.
"""
import re

path = r"c:\Users\mjrts\Desktop\Grobe\GrobeCam\ui\controls_panel.py"
content = open(path, encoding="utf-8").read()

GOOD_STYLE = '''"""
            QGroupBox {{
                background: #1c1c2e;
                border: 1px solid #2e2e48;
                border-radius: 10px;
                margin-top: 18px;
                padding-top: 14px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                top: 2px;
                padding: 2px 8px;
                background: #1c1c2e;
                color: #9a6fcc;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
            }}
        """'''

# Pattern: any inline QGroupBox style with the old bad pattern
# Match:  """<whitespace>QGroupBox {<content>padding: 8px;<content>}..."""
pattern = re.compile(
    r'"""\s*\n\s*QGroupBox\s*\{[^}]*?padding:\s*8px;[^}]*?\}[^"]*?"""',
    re.DOTALL
)

matches = pattern.findall(content)
print(f"Found {len(matches)} old-style QGroupBox blocks to replace")

fixed = pattern.sub(GOOD_STYLE, content)
open(path, "w", encoding="utf-8").write(fixed)
print("Done. Saved controls_panel.py")
