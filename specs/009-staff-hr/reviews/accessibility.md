# Accessibility Review: Staff and Human Resources

**Date**: 2027-01-02 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No failures in the automated checks. SC-001 and SC-006 still need a person with a real phone, a keyboard
and a screen reader.

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | A staff record, my record, my salary slip, staff leave, attendance, payroll, one person's salary, a draft slip, leaving and the report | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling of the page | The same | Normal text, then every text doubled and set right to left |
| The journey from joining to leaving | Both sizes | `e2e/tests/hr.spec.ts` |

## Not checked

- Keyboard only, from start to end.
- Asking for leave on a phone, timed (SC-001). The browser journey does not send a leave request.
- The forms to add a kind of leave, decide leave or change a closed day.
- Any screen reader, a real phone, browser zoom, high contrast or voice control.
- Real translations. Only English exists.
