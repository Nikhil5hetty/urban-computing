"""Page chrome of the Streamlit prototype (UC-098): app bar, view tabs, page width.

THEME (UC-108, D-044) holds the app's colours: navy, dark navy, amber and the light ground of
the Swiss Joint Master's site (mcs.unibnf.ch, theme jmcs-modern2) with the slides' charcoal
ink, hairlines and 16 px cards (slides/deck/template.html). Amber is decoration only (thin
rules; amber text fails contrast and amber means "at risk"). No university, programme or
operator logo, name of an operator or operator colour (AGENTS.md §4.8). The view switcher stays
an `st.radio` (tests read it); CSS draws it as a tab bar. Pure strings, no Streamlit calls.
"""

from __future__ import annotations

APP_NAME = "Swiss public-transport assistant"
TAGLINE = "Explanations from fuzzy linguistic summaries"
PROTOTYPE_TAG = "Student prototype"
SEMINAR = "Seminar Urban Computing · AS 2026"

THEME = {
    "navy": "#04378B",  # primary: buttons, active tab, links (mcs.unibnf.ch)
    "navy_dark": "#021F50",  # hero gradient end (mcs.unibnf.ch)
    "amber": "#F7A800",  # decoration only: thin rules (mcs.unibnf.ch headings)
    "ground": "#F7F8F9",  # page ground (mcs.unibnf.ch)
    "card": "#FFFFFF",
    "ink": "#212121",  # text (slides: charcoal)
    "ink2": "#4A4A4A",  # secondary text
    "ink3": "#5A5A5A",  # captions (slides: anthracite)
    "line": "#DCDCDC",  # hairlines (slides: silver)
    "rule": "#ECEDEF",  # light rules and bar tracks
    "tint": "#EAF0FA",  # navy tint (change box)
}
NAV_KEY = "app_nav"  # st.container key of the bar + tabs -> CSS class st-key-app_nav

# A route mark of our own: two stops joined by a line (not an operator symbol).
MARK_SVG = (
    '<svg viewBox="0 0 32 32" width="32" height="32" aria-hidden="true" focusable="false">'
    '<rect width="32" height="32" rx="8" fill="#04378B"/>'
    '<path d="M9 22 C 13 22, 13 10, 17 10 L 23 10" stroke="#FFFFFF" stroke-width="2.6" '
    'fill="none" stroke-linecap="round"/>'
    '<circle cx="9" cy="22" r="3.2" fill="#FFFFFF"/><circle cx="23" cy="10" r="3.2" '
    'fill="#FFFFFF"/></svg>'
)

_N = f".st-key-{NAV_KEY}"
CSS = f"""<style>
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stDecoration"] {{ display: none; }}
[data-testid="stMainBlockContainer"] {{ max-width: 1080px; padding-top: 1rem;
  padding-bottom: 3rem; }}
{_N} {{
  background: #FFFFFF; border: 1px solid #DCDCDC; border-radius: 16px;
  border-top: 4px solid {THEME["amber"]};
  padding: 14px 20px 0; gap: 6px;
  box-shadow: 0 1px 2px rgba(23,24,26,.05), 0 4px 14px rgba(23,24,26,.05);
}}
.ac-bar {{ display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
  font-family: Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
.ac-mark {{ display: inline-flex; flex: 0 0 auto; }}
.ac-titles {{ flex: 1 1 260px; min-width: 0; line-height: 1.25; }}
.ac-name {{ font-weight: 700; font-size: 1.05rem; color: #212121; }}
.ac-tag {{ font-size: .85rem; color: #4A4A4A; }}
.ac-proto {{ font-size: .75rem; font-weight: 600; letter-spacing: .03em; text-transform: uppercase;
  color: #4A4A4A; border: 1px solid #DCDCDC; border-radius: 999px; padding: 4px 10px;
  white-space: nowrap; }}
{_N} [data-testid="stRadio"] {{ margin-top: 4px; }}
{_N} [role="radiogroup"] {{ display: flex; flex-wrap: nowrap; gap: 2px; overflow-x: auto;
  scrollbar-width: none; }}
{_N} [role="radiogroup"]::-webkit-scrollbar {{ display: none; }}
{_N} [data-testid="stRadioOption"] {{
  margin: 0; padding: 10px 14px 9px; min-height: 44px; display: flex; align-items: center;
  border-bottom: 3px solid transparent; border-radius: 0; white-space: nowrap; cursor: pointer;
}}
{_N} [data-testid="stRadioOption"] > div > div:not([data-testid]) {{ display: none; }}
{_N} [data-testid="stRadioOption"] p {{ font-weight: 500; color: #4A4A4A; font-size: .95rem;
  margin: 0; }}
{_N} [data-testid="stRadioOption"]:hover p {{ color: #212121; }}
{_N} [data-testid="stRadioOption"][data-selected="true"] {{ border-bottom-color: #04378B; }}
{_N} [data-testid="stRadioOption"][data-selected="true"] p {{ color: #04378B; font-weight: 700; }}
{_N} [data-testid="stRadioOption"]:has(input:focus-visible) {{
  outline: 3px solid #04378B; outline-offset: -3px; }}
@media (max-width: 700px) {{
  [data-testid="stMainBlockContainer"] {{ padding-left: .75rem; padding-right: .75rem; }}
  {_N} {{ padding: 12px 12px 0; border-radius: 14px; }}
  .ac-tag, .ac-proto {{ display: none; }}
  {_N} [data-testid="stRadioOption"] {{ padding: 10px 10px 9px; }}
}}
</style>"""


def bar_html() -> str:
    """The app bar: route mark, app name, tagline and the prototype tag (HTML)."""
    return (
        f'<div class="ac-bar"><span class="ac-mark">{MARK_SVG}</span>'
        f'<div class="ac-titles"><div class="ac-name">{APP_NAME}</div>'
        f'<div class="ac-tag">{TAGLINE} · {SEMINAR}</div></div>'
        f'<span class="ac-proto">{PROTOTYPE_TAG}</span></div>'
    )
