"""Two small pieces of browser code: a CSV button that needs no request to the server, and closing the menu on phones.

Both use st.components.v2 with fixed code from this file. Data reaches them as values, never as code or HTML.
"""
import streamlit as st

_DOWNLOAD_JS = """
export default function ({ data, parentElement }) {
  const button = parentElement.querySelector('button');
  button.textContent = data.label;
  button.onclick = () => {
    const url = URL.createObjectURL(new Blob(['\\ufeff' + data.csv], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = data.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  };
}
"""
_DOWNLOAD_CSS = """
button { font: inherit; font-family: var(--st-font); font-size: 1rem; line-height: 1.6; min-height: 2.5rem; padding: .25rem .75rem; cursor: pointer;
  color: var(--st-text-color); background: var(--st-background-color); border: 1px solid var(--st-border-color); border-radius: var(--st-button-radius, .5rem); }
button:hover { color: var(--st-primary-color); border-color: var(--st-primary-color); }
button:focus-visible { outline: 3px solid var(--st-primary-color); outline-offset: 2px; }
"""

# Streamlit closes its menu on a narrow screen when the page outside the menu is pressed. This sends that press after a page change.
# It uses no Streamlit class names. If Streamlit changes, the menu simply stays open, as before.
_CLOSE_JS = """
let shown = null;
export default function ({ data, parentElement }) {
  const changed = shown !== null && shown !== data.page;
  shown = data.page;
  if (changed && window.matchMedia('(max-width: 768px)').matches) {
    const from = parentElement.host || parentElement;
    setTimeout(() => from.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, composed: true })), 0);
  }
}
"""

_download = st.components.v2.component('night_owl_csv', html='<button type="button"></button>', css=_DOWNLOAD_CSS, js=_DOWNLOAD_JS)
_close = st.components.v2.component('night_owl_menu', html='<span></span>', js=_CLOSE_JS)


def csv_button(df, name, label, key):
    """A CSV that is already in the page, so one click saves it at once. It has the same content as ui.download."""
    _download(data={'csv': df.to_csv(index=False), 'name': name + '.csv', 'label': label}, key=key)


def close_menu_on_change(page):
    """Call once per run, at the same place, with the name of the open page."""
    with st.container(key='no_menu'):
        _close(data={'page': page}, key='menu_close')
