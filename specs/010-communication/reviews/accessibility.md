# Accessibility Review: Communication

**Date**: 2027-01-02 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No failures in the automated checks. SC-001 and SC-006 still need a person with a real phone, a keyboard
and a screen reader.

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | Settings, writing a circular, circulars, school news, family and teacher messages, a leader's view | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling of the page | The same | Normal text, then every text doubled and set right to left |
| The journey from settings to a conversation | Both sizes | `e2e/tests/communication.spec.ts` |

## Not checked

- Keyboard only, from start to end.
- Alerts, attached files, SMS and WhatsApp settings, and "My notices" for staff, in a browser.
- Writing a notice on a phone, timed (SC-001).
- Any screen reader, a real phone, browser zoom, high contrast or voice control.
- Real translations. Only English exists.
