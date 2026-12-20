"""Composants de présentation partagés pour l'interface Streamlit."""

from html import escape
from typing import Any, Literal, Optional, Sequence, Tuple

import streamlit as st


_STYLES = """
<style>
:root {
  --sh-navy: #17213d;
  --sh-ink: #1d2942;
  --sh-muted: #66738c;
  --sh-violet: #6558e8;
  --sh-violet-strong: #5145d2;
  --sh-blue: #3974db;
  --sh-success: #16836b;
  --sh-warning: #a96513;
  --sh-danger: #c34458;
  --sh-border: #e5e9f2;
  --sh-surface: #ffffff;
  --sh-surface-soft: #f8f9fd;
  --sh-canvas: #f6f7fb;
  --sh-radius-sm: 0.55rem;
  --sh-radius-md: 0.8rem;
  --sh-radius-lg: 1.05rem;
  --sh-shadow-sm: 0 0.25rem 0.75rem rgba(23, 33, 61, 0.045);
  --sh-shadow-md: 0 0.65rem 1.65rem rgba(23, 33, 61, 0.075);
  --sh-font: Inter, "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
}
body {
  color: var(--sh-ink);
  font-family: "Segoe UI", Inter, sans-serif;
}
body h1,
body h2,
body h3,
body h4 {
  color: var(--sh-navy);
  font-weight: 700;
  letter-spacing: -0.015em;
}
body p,
body li {
  line-height: 1.55;
}
body label {
  color: #4f5c73 !important;
  font-weight: 600 !important;
}
body button {
  min-height: 2.55rem;
  border-radius: 0.7rem !important;
  font-weight: 650 !important;
  transition: border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
}
body button:hover {
  border-color: #c9c5ff;
  box-shadow: 0 0.2rem 0.65rem rgba(23, 35, 59, 0.08);
}
body button:focus-visible,
body input:focus-visible,
body textarea:focus-visible,
body [role="combobox"]:focus-visible,
body [role="tab"]:focus-visible {
  outline: 2px solid rgba(103, 88, 232, 0.55);
  outline-offset: 2px;
}
body input:not([type="checkbox"]):not([type="radio"]),
body textarea,
body [role="combobox"] {
  border-radius: 0.65rem !important;
}
body input:not([type="checkbox"]):not([type="radio"]),
body textarea {
  border-color: #dce1eb !important;
  background-color: #ffffff !important;
  color: var(--sh-ink) !important;
}
body input::placeholder,
body textarea::placeholder {
  color: #8a94a7;
}
body [role="tablist"] {
  gap: 0.35rem;
  border-bottom: 1px solid var(--sh-border);
}
body [role="tab"] {
  border-radius: 0.65rem 0.65rem 0 0;
  color: var(--sh-muted);
  font-weight: 650;
}
body [role="tab"][aria-selected="true"] {
  color: var(--sh-violet);
  background: #f1f0ff;
}
body [role="tabpanel"] {
  padding: 1rem;
  border: 1px solid var(--sh-border);
  border-top: 0;
  border-radius: 0 0 0.9rem 0.9rem;
  background: var(--sh-surface);
  box-shadow: 0 0.3rem 0.9rem rgba(23, 35, 59, 0.035);
}
body [role="grid"] {
  border: 1px solid var(--sh-border);
  border-radius: 0.8rem;
  background: var(--sh-surface);
}
body table {
  border-collapse: separate;
  border-spacing: 0;
  border-color: var(--sh-border);
}
body th {
  color: var(--sh-navy);
  background: #f6f7fc;
  font-weight: 700;
}
body [role="alert"] {
  border-radius: 0.75rem;
}
body hr {
  border-color: var(--sh-border);
}
.st-key-shsidebarshell {
  min-height: calc(100vh - 2rem);
  margin: 0.25rem 0;
  padding: 1rem 0.85rem;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 1rem;
  color: #f3f5fb;
  background: linear-gradient(165deg, #111b35 0%, #192747 58%, #222b55 100%);
  box-shadow: 0 0.75rem 1.8rem rgba(17, 27, 53, 0.16);
}
.st-key-shsidebarshell a,
.st-key-shsidebarshell a * {
  border-radius: 0.65rem;
  color: #e5e9f4 !important;
  transition: background-color 140ms ease, color 140ms ease;
}
.st-key-shsidebarshell a:hover,
.st-key-shsidebarshell a:hover * {
  color: #ffffff !important;
  background: rgba(255, 255, 255, 0.1);
}
.st-key-shsidebarshell button,
.st-key-shsidebarshell button * {
  border-color: rgba(255, 255, 255, 0.18);
  color: #ffffff !important;
  background: rgba(255, 255, 255, 0.08);
}
.st-key-shsidebarshell button:hover,
.st-key-shsidebarshell button:hover * {
  border-color: rgba(255, 255, 255, 0.35);
  color: #ffffff !important;
  background: rgba(255, 255, 255, 0.14);
}

.sh-brand {
  padding: 0.9rem 0.25rem 1rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.13);
  color: #ffffff;
}
.sh-brand-name {
  margin: 0;
  font-size: 1.02rem;
  font-weight: 750;
  letter-spacing: 0.11em;
}
.sh-brand-caption {
  margin: 0.35rem 0 0;
  color: #bdc8dc;
  font-size: 0.78rem;
}
.sh-sidebar-label {
  margin: 1.15rem 0 0.4rem;
  color: #9eabc5;
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
.sh-account-card {
  margin: 0.35rem 0 0.9rem;
  padding: 0.85rem;
  border: 1px solid rgba(255, 255, 255, 0.13);
  border-radius: 0.85rem;
  background: rgba(255, 255, 255, 0.065);
}
.sh-account-top {
  display: flex;
  align-items: center;
  gap: 0.65rem;
}
.sh-account-avatar {
  display: inline-flex;
  flex: 0 0 2.35rem;
  align-items: center;
  justify-content: center;
  width: 2.35rem;
  height: 2.35rem;
  border-radius: 0.75rem;
  color: #ffffff;
  background: linear-gradient(145deg, #8177ff, #5c52d8);
  font-size: 0.76rem;
  font-weight: 750;
}
.sh-user-name {
  margin: 0;
  color: #ffffff;
  font-weight: 700;
}
.sh-role-pill {
  display: inline-block;
  margin-top: 0.2rem;
  padding: 0.12rem 0.45rem;
  border-radius: 999px;
  color: #e4e0ff;
  background: rgba(132, 119, 255, 0.2);
  font-size: 0.67rem;
  font-weight: 700;
}
.sh-user-meta {
  margin: 0.65rem 0 0;
  color: #bdc8dc;
  font-size: 0.78rem;
  line-height: 1.4;
  overflow-wrap: anywhere;
}
.sh-backend-status {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0.85rem 0 0.2rem;
  padding: 0.65rem 0.7rem;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 0.7rem;
  color: #d9e2f2;
  background: rgba(255, 255, 255, 0.055);
  font-size: 0.76rem;
}
.sh-status-dot {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: #f0ad4e;
  box-shadow: 0 0 0 0.2rem rgba(240, 173, 78, 0.15);
}
.sh-status-online { background: #42c89b; box-shadow: 0 0 0 0.2rem rgba(66, 200, 155, 0.15); }
.sh-status-offline { background: #f07e82; box-shadow: 0 0 0 0.2rem rgba(240, 126, 130, 0.15); }
.sh-page-header {
  margin: 0.15rem 0 1.35rem;
  padding: 1.55rem 1.75rem;
  border: 1px solid var(--sh-border);
  border-left: 4px solid var(--sh-violet);
  border-radius: 1rem;
  background:
    radial-gradient(circle at 90% 15%, rgba(103, 88, 232, 0.08), transparent 28%),
    linear-gradient(115deg, #ffffff 0%, #fafaff 100%);
  box-shadow: 0 0.5rem 1.4rem rgba(23, 35, 59, 0.045);
}
.sh-eyebrow {
  display: inline-block;
  margin: 0 0 0.6rem;
  padding: 0.28rem 0.62rem;
  border-radius: 999px;
  color: var(--sh-violet);
  background: #efeeff;
  font-size: 0.68rem;
  font-weight: 750;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}
.sh-page-title {
  margin: 0;
  color: var(--sh-navy);
  font-size: clamp(1.55rem, 2.8vw, 2.15rem);
  font-weight: 760;
  line-height: 1.18;
}
.sh-page-description {
  max-width: 70rem;
  margin: 0.55rem 0 0;
  color: var(--sh-muted);
  font-size: 0.96rem;
  line-height: 1.55;
}
.sh-section-title {
  margin: 0 0 0.25rem;
  color: var(--sh-navy);
  font-size: 1.13rem;
  font-weight: 720;
}
.sh-section-description {
  margin: 0 0 0.8rem;
  color: var(--sh-muted);
  font-size: 0.87rem;
  line-height: 1.5;
}
.sh-section-kicker {
  margin: 0 0 0.25rem;
  color: var(--sh-violet);
  font-size: 0.67rem;
  font-weight: 750;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
.sh-stepper {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(2.5rem, 0.42fr) minmax(0, 1fr) minmax(2.5rem, 0.42fr) minmax(0, 1fr);
  align-items: start;
  margin: 0.2rem 0 1.5rem;
}
.sh-step {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.55rem;
  min-width: 0;
  padding: 0.15rem 0.25rem;
  border: 0;
  color: var(--sh-muted);
  background: transparent;
  font-size: 0.8rem;
  font-weight: 600;
  line-height: 1.35;
  text-align: center;
}
.sh-step-number {
  display: inline-flex;
  flex: 0 0 2.35rem;
  align-items: center;
  justify-content: center;
  width: 2.35rem;
  height: 2.35rem;
  border: 1px solid #dfe3ed;
  border-radius: 50%;
  color: var(--sh-muted);
  background: #ffffff;
  box-shadow: 0 0.2rem 0.6rem rgba(23, 35, 59, 0.06);
  font-size: 0.82rem;
  font-weight: 750;
}
.sh-step-connector {
  align-self: start;
  height: 2px;
  margin-top: 1.32rem;
  background: #e2e5ed;
}
.sh-step-connector-complete {
  background: var(--sh-violet);
}
.sh-step-current {
  color: var(--sh-navy);
}
.sh-step-current .sh-step-number,
.sh-step-complete .sh-step-number {
  border-color: var(--sh-violet);
  color: #ffffff;
  background: var(--sh-violet);
}
.sh-step-complete {
  color: var(--sh-navy);
}
.sh-metric-card {
  height: 100%;
  padding: 1.05rem 1.1rem;
  border: 1px solid var(--sh-border);
  border-radius: 0.95rem;
  background: linear-gradient(155deg, #ffffff 0%, #fbfbff 100%);
  box-shadow: 0 0.3rem 0.9rem rgba(23, 35, 59, 0.04);
  transition: border-color 140ms ease, transform 140ms ease, box-shadow 140ms ease;
}
.sh-metric-card:hover {
  transform: translateY(-2px);
  border-color: #d1cdfb;
  box-shadow: 0 0.55rem 1.2rem rgba(23, 35, 59, 0.07);
}
.sh-metric-label {
  margin: 0;
  color: var(--sh-muted);
  font-size: 0.78rem;
  font-weight: 600;
}
.sh-metric-value {
  margin: 0.42rem 0 0;
  color: var(--sh-navy);
  font-size: 1.7rem;
  font-weight: 760;
  line-height: 1.1;
}
.sh-empty-state {
  padding: 1.55rem 1.65rem;
  border: 1px solid var(--sh-border);
  border-left: 4px solid var(--sh-violet);
  border-radius: 0.95rem;
  color: var(--sh-muted);
  background: linear-gradient(110deg, #ffffff 0%, #f8f8ff 100%);
  box-shadow: 0 0.3rem 0.9rem rgba(23, 35, 59, 0.04);
}
.sh-empty-title {
  margin: 0 0 0.3rem;
  color: var(--sh-navy);
  font-weight: 700;
}
.sh-empty-description {
  margin: 0;
  font-size: 0.88rem;
  line-height: 1.5;
}
.sh-offer-card {
  display: flex;
  flex-direction: column;
  gap: 0.8rem;
  min-height: 12.5rem;
  margin-bottom: 0.8rem;
  padding: 1.15rem 1.2rem;
  border: 1px solid var(--sh-border);
  border-radius: 0.95rem;
  background: linear-gradient(145deg, #ffffff 0%, #fafaff 100%);
  box-shadow: 0 0.35rem 1rem rgba(20, 33, 61, 0.055);
  transition: border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
}
.sh-offer-card:hover {
  transform: translateY(-2px);
  border-color: #c9c5ff;
  box-shadow: 0 0.65rem 1.3rem rgba(20, 33, 61, 0.09);
}
.sh-offer-card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}
.sh-offer-id {
  margin: 0 0 0.35rem;
  color: var(--sh-violet);
  font-size: 0.68rem;
  font-weight: 750;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
.sh-offer-title {
  margin: 0;
  color: var(--sh-navy);
  font-size: 1.02rem;
  font-weight: 720;
  line-height: 1.35;
  overflow-wrap: anywhere;
}
.sh-offer-company {
  margin: -0.25rem 0 0;
  color: var(--sh-muted);
  font-size: 0.85rem;
  font-weight: 550;
}
.sh-offer-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.sh-offer-badge {
  display: inline-flex;
  align-items: center;
  padding: 0.27rem 0.58rem;
  border: 1px solid #e7e5ff;
  border-radius: 999px;
  color: #5148c7;
  background: #f3f2ff;
  font-size: 0.72rem;
  font-weight: 650;
}
.sh-offer-badge-muted {
  border-color: #e4e8f0;
  color: #68758b;
  background: #f7f8fb;
}
.sh-offer-description {
  margin: 0;
  color: #536078;
  font-size: 0.82rem;
  line-height: 1.5;
}
.sh-auth-panel {
  padding: 1.5rem;
  border: 1px solid var(--sh-border);
  border-radius: 1rem;
  background: #ffffff;
  box-shadow: 0 0.6rem 1.7rem rgba(23, 35, 59, 0.06);
}
.sh-auth-note {
  margin: 0.8rem 0;
  padding: 0.9rem 1rem;
  border: 1px solid #e8e6ff;
  border-radius: 0.8rem;
  color: #505a72;
  background: #f7f6ff;
  font-size: 0.87rem;
  line-height: 1.55;
}
@media (max-width: 760px) {
  body [role="tabpanel"] {
    padding: 0.8rem;
  }
  body button {
    min-height: 2.4rem;
  }
  .sh-stepper {
    grid-template-columns: 1fr;
    gap: 0.45rem;
  }
  .sh-step {
    flex-direction: row;
    justify-content: flex-start;
    text-align: left;
  }
  .sh-step-number {
    flex-basis: 2rem;
    width: 2rem;
    height: 2rem;
  }
  .sh-step-connector {
    display: none;
  }
  .sh-page-header {
    padding: 1.25rem;
  }
  .st-key-shsidebarshell {
    min-height: 0;
  }
  .sh-offer-card {
    min-height: 0;
  }
}

.stApp,
[data-testid="stAppViewContainer"] {
  color: var(--sh-ink);
  background: var(--sh-canvas);
  font-family: var(--sh-font);
}
.block-container {
  max-width: 1440px;
  padding-top: 1.65rem;
  padding-bottom: 3rem;
}
body h1,
body h2,
body h3,
body h4,
body h5 {
  color: var(--sh-navy);
  font-family: var(--sh-font);
  letter-spacing: -0.025em;
}
body h1 { font-size: clamp(1.7rem, 2.8vw, 2.35rem); line-height: 1.15; }
body h2 { font-size: clamp(1.3rem, 2vw, 1.7rem); line-height: 1.25; }
body h3 { font-size: 1.2rem; line-height: 1.35; }
body h4, body h5 { line-height: 1.4; }
body p,
body li {
  color: inherit;
  line-height: 1.6;
}
body label {
  color: #43516c !important;
  font-weight: 600 !important;
}

.sh-page-header {
  margin-bottom: 1.6rem;
  padding: clamp(1.2rem, 2.5vw, 1.9rem);
  border: 1px solid var(--sh-border);
  border-left: 4px solid var(--sh-violet);
  border-radius: var(--sh-radius-lg);
  background:
    radial-gradient(circle at 92% 10%, rgba(101, 88, 232, 0.1), transparent 30%),
    linear-gradient(120deg, #ffffff 0%, #fbfbff 100%);
  box-shadow: var(--sh-shadow-sm);
}
.sh-eyebrow {
  color: var(--sh-violet-strong);
  background: #f0efff;
  letter-spacing: 0.11em;
}
.sh-page-title { letter-spacing: -0.035em; }
.sh-page-description { color: var(--sh-muted); }
.sh-section-title {
  margin-top: 0.35rem;
  font-size: 1.16rem;
  letter-spacing: -0.02em;
}
.sh-section-description { color: var(--sh-muted); }

.st-key-shsidebarshell {
  min-height: calc(100vh - 1.5rem);
  margin: 0.25rem;
  padding: 1.05rem 0.9rem;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 1.1rem;
  background: linear-gradient(160deg, #151e3b 0%, #1b2b50 58%, #283466 100%);
  box-shadow: 0 1rem 2.4rem rgba(18, 29, 58, 0.2);
}
.sh-brand {
  padding: 0.9rem 0.3rem 1.05rem;
  border-bottom-color: rgba(255, 255, 255, 0.14);
}
.sh-brand-name { letter-spacing: 0.09em; }
.sh-brand-caption,
.sh-user-meta { color: #c5cee0; }
.sh-sidebar-label { color: #aeb9d1; }
.sh-account-card {
  border-color: rgba(255, 255, 255, 0.15);
  border-radius: var(--sh-radius-md);
  background: rgba(255, 255, 255, 0.075);
}
.sh-account-avatar {
  border-radius: var(--sh-radius-sm);
  background: linear-gradient(145deg, #8177ff, #526de0);
}
.sh-role-pill {
  color: #eeeaff;
  background: rgba(132, 119, 255, 0.24);
}
.st-key-shsidebarshell [data-testid="stPageLink"] a,
.st-key-shsidebarshell a {
  min-height: 2.55rem;
  border-radius: var(--sh-radius-sm);
  color: #e5eaf5 !important;
  transition: background-color 140ms ease, color 140ms ease, transform 140ms ease;
}
.st-key-shsidebarshell [data-testid="stPageLink"] a:hover,
.st-key-shsidebarshell a:hover {
  color: #ffffff !important;
  background: rgba(255, 255, 255, 0.105);
}
.st-key-shsidebarshell a[aria-current="page"],
.st-key-shsidebarshell a[aria-current="page"] * {
  color: #ffffff !important;
  background: rgba(131, 120, 255, 0.25);
}
.st-key-shsidebarshell a:focus-visible,
.st-key-shsidebarshell button:focus-visible {
  outline-color: #b7b0ff;
}
.sh-backend-status {
  border-color: rgba(255, 255, 255, 0.14);
  border-radius: var(--sh-radius-sm);
  background: rgba(255, 255, 255, 0.07);
}

.sh-metric-card,
.sh-empty-state,
.sh-offer-card,
.sh-auth-panel,
.sh-auth-note {
  border-radius: var(--sh-radius-lg);
  box-shadow: var(--sh-shadow-sm);
}
.sh-metric-card {
  border-color: var(--sh-border);
  background: linear-gradient(150deg, #ffffff, #fbfbff);
}
.sh-metric-card:hover,
.sh-offer-card:hover {
  border-color: #cbc6ff;
  box-shadow: var(--sh-shadow-md);
}
.sh-metric-label { color: var(--sh-muted); }
.sh-metric-value { color: var(--sh-navy); letter-spacing: -0.035em; }
.sh-empty-state {
  border-color: var(--sh-border);
  border-left-color: var(--sh-violet);
  background: linear-gradient(115deg, #ffffff, #f8f8ff);
}
.sh-empty-description { color: var(--sh-muted); }
.sh-offer-card {
  border-color: var(--sh-border);
  background: linear-gradient(145deg, #ffffff, #fbfbff);
}
.sh-offer-badge {
  border-color: #e2dfff;
  color: #5045c5;
  background: #f3f2ff;
}
.sh-offer-badge-muted {
  border-color: var(--sh-border);
  color: var(--sh-muted);
  background: var(--sh-surface-soft);
}
.sh-auth-panel {
  padding: clamp(1.1rem, 2vw, 1.6rem);
  border-color: var(--sh-border);
  box-shadow: var(--sh-shadow-md);
}
.sh-auth-note {
  border-color: #e5e1ff;
  background: #f7f6ff;
}

.stButton > button,
.stDownloadButton > button,
.stFormSubmitButton > button,
button[data-testid="stBaseButton-secondary"] {
  min-height: 2.65rem;
  padding: 0.55rem 0.95rem;
  border: 1px solid #dfe4ef;
  border-radius: var(--sh-radius-sm) !important;
  color: #283651;
  background: #ffffff;
  box-shadow: 0 1px 2px rgba(23, 33, 61, 0.035);
  font-weight: 650 !important;
}
.stButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"],
button[data-testid="stBaseButton-primary"] {
  border-color: var(--sh-violet);
  color: #ffffff;
  background: linear-gradient(135deg, var(--sh-violet), #554bd4);
  box-shadow: 0 0.25rem 0.65rem rgba(101, 88, 232, 0.2);
}
.stButton > button:hover,
.stDownloadButton > button:hover,
.stFormSubmitButton > button:hover {
  border-color: #c8c3ff;
  color: var(--sh-navy);
  background: #f8f7ff;
  box-shadow: 0 0.3rem 0.8rem rgba(23, 33, 61, 0.08);
  transform: translateY(-1px);
}
.stButton > button[kind="primary"]:hover,
.stDownloadButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover {
  border-color: var(--sh-violet-strong);
  color: #ffffff;
  background: var(--sh-violet-strong);
}
.st-key-shsidebarshell .stButton > button {
  border-color: rgba(255, 255, 255, 0.2) !important;
  color: #ffffff !important;
  background: rgba(255, 255, 255, 0.085) !important;
  box-shadow: none;
}
.st-key-shsidebarshell .stButton > button:hover {
  border-color: rgba(255, 255, 255, 0.35) !important;
  color: #ffffff !important;
  background: rgba(255, 255, 255, 0.15) !important;
}
.stButton > button:disabled,
.stDownloadButton > button:disabled,
.stFormSubmitButton > button:disabled {
  color: #8d96a8;
  background: #f0f2f6;
  box-shadow: none;
  transform: none;
}
[class*="st-key-shdanger-"] button,
.sh-danger-action button {
  border-color: #f0cbd1 !important;
  color: #a93246 !important;
  background: #fff7f8 !important;
}
[class*="st-key-shdanger-"] button:hover,
.sh-danger-action button:hover {
  border-color: #e3a8b2 !important;
  color: #8f2638 !important;
  background: #ffedef !important;
}
body button:focus-visible,
body input:focus-visible,
body textarea:focus-visible,
body [role="combobox"]:focus-visible,
body [role="tab"]:focus-visible {
  outline: 3px solid rgba(101, 88, 232, 0.35);
  outline-offset: 2px;
}

body input:not([type="checkbox"]):not([type="radio"]),
body textarea,
body [data-baseweb="select"] > div,
body [data-baseweb="input"] > div,
body [data-baseweb="textarea"] > div {
  border-color: #dce2ed !important;
  border-radius: var(--sh-radius-sm) !important;
  color: var(--sh-ink) !important;
  background: #ffffff !important;
  box-shadow: none;
}
body input:not([type="checkbox"]):not([type="radio"]),
body textarea {
  min-height: 2.65rem;
}
body input:focus,
body textarea:focus,
body [data-baseweb="select"]:focus-within > div,
body [data-baseweb="input"]:focus-within > div,
body [data-baseweb="textarea"]:focus-within > div {
  border-color: var(--sh-violet) !important;
  box-shadow: 0 0 0 3px rgba(101, 88, 232, 0.12) !important;
}
body input::placeholder,
body textarea::placeholder {
  color: #8994a9;
}
body [data-baseweb="tag"] {
  border-radius: 999px;
  color: #4f45bd;
  background: #f0efff;
}

body [role="tablist"] {
  gap: 0.4rem;
  border-bottom-color: var(--sh-border);
}
body [role="tab"] {
  min-height: 2.75rem;
  border-radius: var(--sh-radius-sm) var(--sh-radius-sm) 0 0;
  color: var(--sh-muted);
  font-weight: 650;
}
body [role="tab"][aria-selected="true"] {
  color: var(--sh-violet-strong);
  background: #f2f1ff;
}
body [role="tabpanel"] {
  border-color: var(--sh-border);
  border-radius: 0 0 var(--sh-radius-md) var(--sh-radius-md);
  background: var(--sh-surface);
  box-shadow: var(--sh-shadow-sm);
}
body [role="grid"],
body table,
div[data-testid="stDataFrame"] {
  border-color: var(--sh-border);
  border-radius: var(--sh-radius-md);
  background: var(--sh-surface);
}
body table { overflow: hidden; }
body th {
  color: var(--sh-navy);
  background: #f5f6fb;
  font-weight: 700;
}
body td { color: #34415b; }
div[data-testid="stAlert"] {
  border: 1px solid var(--sh-border);
  border-radius: var(--sh-radius-md);
  box-shadow: var(--sh-shadow-sm);
}
div[data-testid="stSpinner"] {
  color: var(--sh-muted);
}
div[data-testid="stSpinner"] svg {
  color: var(--sh-violet);
}
body hr { border-color: var(--sh-border); }

@media (max-width: 1024px) {
  .block-container {
    padding-right: 1.5rem;
    padding-left: 1.5rem;
  }
  .st-key-shsidebarshell {
    padding-right: 0.75rem;
    padding-left: 0.75rem;
  }
}
@media (max-width: 760px) {
  .block-container {
    padding: 1.1rem 1rem 2rem;
  }
  .st-key-shsidebarshell {
    min-height: 0;
    margin: 0.15rem;
    padding: 0.75rem;
    border-radius: var(--sh-radius-md);
  }
  .sh-page-header { margin-bottom: 1.1rem; }
  .sh-metric-card { padding: 0.85rem; }
  .sh-metric-value { font-size: 1.45rem; }
  .sh-offer-card { min-height: 0; }
  body [role="tabpanel"] { padding: 0.75rem; }
  .stButton > button,
  .stDownloadButton > button,
  .stFormSubmitButton > button {
    min-height: 2.75rem;
  }
}
@media (max-width: 420px) {
  .block-container { padding-right: 0.75rem; padding-left: 0.75rem; }
  .sh-page-header { padding: 1rem; }
  .sh-eyebrow { font-size: 0.62rem; }
  .sh-section-title { font-size: 1.05rem; }
}
</style>
"""

_NAV_ITEMS = (
    ("app.py", "Vue d'ensemble", ":material/dashboard:"),
    ("pages/1_Importer_CV.py", "Gestion des CV", ":material/description:"),
    ("pages/2_Saisir_Offre.py", "Offres d'emploi", ":material/work:"),
    ("pages/3_Resultats.py", "Résultats d'analyse", ":material/analytics:"),
    ("pages/4_Historique.py", "Historique", ":material/history:"),
    ("pages/6_Quiz.py", "Quiz CV × Offre", ":material/quiz:"),
    ("pages/7_Interview.py", "Simulation d'entretien", ":material/forum:"),
    ("pages/5_Referentiel.py", "Référentiel", ":material/library_books:"),
    ("pages/5_Admin.py", "Administration", ":material/admin_panel_settings:"),
)


def configure_page(
    title: str,
    icon: str = "🎯",
    layout: Literal["centered", "wide"] = "wide",
) -> None:
    """Applique les options de page et la couche de style partagée."""
    st.set_page_config(
        page_title=title,
        page_icon=icon,
        layout=layout,
        initial_sidebar_state="auto",
    )
    st.markdown(_STYLES, unsafe_allow_html=True)


def render_brand() -> None:
    """Affiche le bloc de marque partagé dans la barre latérale."""
    st.markdown(
        '<div class="sh-brand">'
        '<p class="sh-brand-name">SMARTHIRE AI</p>'
        '<p class="sh-brand-caption">Recrutement augmenté par l’IA</p>'
        "</div>",
        unsafe_allow_html=True,
    )


def render_sidebar_navigation(
    user: Optional[dict] = None,
    backend_online: Optional[bool] = None,
) -> None:
    """Affiche le panneau de marque, le compte et les liens autorisés."""
    role_value = str(user.get("role", "")).strip().lower() if user else ""
    general_items = _NAV_ITEMS[:7]
    authorized_items = list(general_items)
    if role_value in {"administrateur", "admin", "recruteur"}:
        authorized_items.append(_NAV_ITEMS[7])
    if role_value == "administrateur":
        authorized_items.append(_NAV_ITEMS[8])

    with st.sidebar:
        with st.container(key="shsidebarshell"):
            render_brand()

            if backend_online is not None:
                status_class = "sh-status-online" if backend_online else "sh-status-offline"
                status_text = "API FastAPI connectée" if backend_online else "API FastAPI hors ligne"
                st.markdown(
                    '<div class="sh-backend-status">'
                    f'<span class="sh-status-dot {status_class}"></span>'
                    f'<span>{escape(status_text)}</span></div>',
                    unsafe_allow_html=True,
                )
                if not backend_online:
                    st.caption("Vérifiez que le backend fonctionne sur le port 8000.")

            if user:
                raw_name = str(user.get("nom", "Utilisateur")).strip() or "Utilisateur"
                name = escape(raw_name)
                email = escape(str(user.get("email", "")))
                role = escape(str(user.get("role", "")).replace("_", " ").title())
                initials = escape("".join(part[0] for part in raw_name.split()[:2]).upper() or "SH")
                st.markdown(
                    '<p class="sh-sidebar-label">Compte connecté</p>'
                    '<div class="sh-account-card">'
                    '<div class="sh-account-top">'
                    f'<span class="sh-account-avatar">{initials}</span>'
                    '<div>'
                    f'<p class="sh-user-name">{name}</p>'
                    f'<span class="sh-role-pill">{role}</span>'
                    "</div></div>"
                    f'<p class="sh-user-meta">{email}</p>'
                    "</div>",
                    unsafe_allow_html=True,
                )

            st.markdown(
                '<p class="sh-sidebar-label">Espace de travail</p>',
                unsafe_allow_html=True,
            )
            for page, label, icon in authorized_items:
                st.page_link(page, label=label, icon=icon)

            if user and st.button(
                "Se déconnecter",
                icon=":material/logout:",
                use_container_width=True,
                key="sh_logout",
            ):
                st.session_state.clear()
                st.rerun()


def render_page_header(title: str, description: str, eyebrow: str = "SMART HIRE AI") -> None:
    """Affiche un en-tête de page cohérent avec le thème."""
    st.markdown(
        '<header class="sh-page-header">'
        f'<p class="sh-eyebrow">{escape(eyebrow)}</p>'
        f'<h1 class="sh-page-title">{escape(title)}</h1>'
        f'<p class="sh-page-description">{escape(description)}</p>'
        "</header>",
        unsafe_allow_html=True,
    )


def render_section_heading(title: str, description: Optional[str] = None) -> None:
    """Affiche un titre de section et, facultativement, son descriptif."""
    content = f'<h2 class="sh-section-title">{escape(title)}</h2>'
    if description:
        content += f'<p class="sh-section-description">{escape(description)}</p>'
    st.markdown(content, unsafe_allow_html=True)


def render_stepper(current_step: int) -> None:
    """Présente les trois étapes du parcours de matching."""
    steps = ("Importer un CV", "Sélectionner une offre", "Analyser la compatibilité")
    markup = ['<nav class="sh-stepper" aria-label="Étapes du parcours">']
    for index, label in enumerate(steps, start=1):
        state = "sh-step-current" if index == current_step else ""
        if index < current_step:
            state = "sh-step-complete"
        current = ' aria-current="step"' if index == current_step else ""
        markup.append(
            f'<div class="sh-step {state}"{current}>'
            f'<span class="sh-step-number">{index}</span>'
            f"<span>{escape(label)}</span></div>"
        )
        if index < len(steps):
            connector_state = (
                "sh-step-connector-complete" if index < current_step else ""
            )
            markup.append(f'<span class="sh-step-connector {connector_state}"></span>')
    markup.append("</nav>")
    st.markdown("".join(markup), unsafe_allow_html=True)


def render_metric_cards(
    metrics: Sequence[Tuple[str, object, Optional[str]]],
) -> None:
    """Affiche des indicateurs en cartes cohérentes sans modifier leurs valeurs."""
    columns = st.columns(len(metrics))
    for column, (label, value, delta) in zip(columns, metrics):
        with column:
            delta_markup = (
                f'<p class="sh-metric-label">{escape(delta)}</p>' if delta else ""
            )
            st.markdown(
                '<div class="sh-metric-card">'
                f'<p class="sh-metric-label">{escape(label)}</p>'
                f'<p class="sh-metric-value">{escape(str(value))}</p>'
                f"{delta_markup}</div>",
                unsafe_allow_html=True,
            )


def render_empty_state(title: str, description: str) -> None:
    """Affiche un état vide lisible et réutilisable."""
    st.markdown(
        '<div class="sh-empty-state">'
        f'<p class="sh-empty-title">{escape(title)}</p>'
        f'<p class="sh-empty-description">{escape(description)}</p>'
        "</div>",
        unsafe_allow_html=True,
    )


def render_data_table(data: Any) -> None:
    """Affiche un tableau dans une surface cohérente avec le design partagé."""
    with st.container(border=True):
        st.dataframe(data, use_container_width=True, hide_index=True)


def render_destructive_button(
    label: str,
    *,
    key: str,
    icon: Optional[str] = None,
    use_container_width: bool = False,
) -> bool:
    """Affiche un bouton destructif avec un style dédié et une clé stable."""
    with st.container(key=f"shdanger-{key}"):
        return st.button(
            label,
            key=f"{key}-button",
            icon=icon,
            type="secondary",
            use_container_width=use_container_width,
        )


def render_offer_catalog_card(
    offer_id: object,
    title: str,
    company: Optional[str],
    competency_count: int,
    date: Optional[str],
    description: Optional[str],
) -> None:
    """Affiche les informations réelles d'une offre sous forme de carte."""
    company_label = (
        company.strip() if company and company.strip() else "Entreprise non renseignée"
    )
    company_markup = (
        f'<p class="sh-offer-company">{escape(company_label)}</p>'
    )
    date_markup = (
        f'<span class="sh-offer-badge sh-offer-badge-muted">'
        f'Ajoutée le {escape(date.strip())}</span>'
        if date and date.strip()
        else ""
    )
    description_markup = ""
    if description and description.strip():
        excerpt = " ".join(description.split())
        if len(excerpt) > 190:
            excerpt = excerpt[:187].rsplit(" ", 1)[0] + "…"
        description_markup = (
            f'<p class="sh-offer-description">{escape(excerpt)}</p>'
        )

    skill_label = (
        f"{competency_count} compétence"
        if competency_count == 1
        else f"{competency_count} compétences"
    )
    st.markdown(
        '<article class="sh-offer-card">'
        '<div class="sh-offer-card-top">'
        '<div>'
        f'<p class="sh-offer-id">Offre #{escape(str(offer_id))}</p>'
        f'<h3 class="sh-offer-title">{escape(title)}</h3>'
        "</div></div>"
        f"{company_markup}"
        '<div class="sh-offer-badges">'
        f'<span class="sh-offer-badge">{escape(skill_label)}</span>'
        f"{date_markup}</div>"
        f"{description_markup}"
        "</article>",
        unsafe_allow_html=True,
    )
