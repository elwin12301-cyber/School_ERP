# Accessibility Review: Admissions

**Date**: 2027-01-02 | **Reviewer**: Claude (AI), who also built the feature | **Target**: WCAG 2.2 AA

**Result**: No known failures in the automated checks. SC-001 and SC-009 still need a person with a real phone, a
keyboard and a screen reader.

| Check | Coverage | How |
|---|---|---|
| Automated WCAG 2.0-2.2 A and AA rules | The list of applications, figures, enquiries, places, setup, entering an application, one application, admission fees and the public admission page | axe, in light and dark, at desktop and Pixel 7 sizes |
| No sideways scrolling of the page | The same | Normal text, then every text doubled and set right to left |
| The main journeys on a phone size | Apply, check, offer, accept, take the fee, admit, test, enquiry | `e2e/tests/admissions.spec.ts` |

Two problems were found and fixed: the name of one button for screen readers did not contain its visible text, and the
tables of figures could not be scrolled with a keyboard.

## Not checked

- Keyboard only, from start to end. The screens use the same controls as earlier features, but no journey was done
  without a mouse.
- The automated checks did not open the dialogs, the family's own application page or the payment page.
- Online payment of a family in a browser. It is covered by server tests only.
- Any screen reader, a real phone, browser zoom, high contrast or voice control.
- Real translations. Only English exists, which many parents may not read well.
