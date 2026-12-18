import streamlit as st


def primary_button(label, key=None):
    return st.button(
        label,
        key=key,
        type="primary",
        width="stretch",
    )


def secondary_button(label, key=None):
    return st.button(
        label,
        key=key,
        type="secondary",
        width="stretch",
    )