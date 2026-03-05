"""
Streamlit Community Cloud default entrypoint.

The main app lives in `oil_gas_econ.py`. This wrapper keeps backwards compatibility
while allowing deployment with the conventional `streamlit_app.py` filename.
"""

import oil_gas_econ  # noqa: F401

