# Evidence it works

Milestone 3 testing, 15 December 2026. Testers are people outside our team. We sent them the live link on WhatsApp and they used it on their own phones. Names are removed; only their role is shown.

## Test listings made by testers

| Date | Tester (role only) | Product listed | How |
| --- | --- | --- | --- |
| 15 Dec 2026 | University student (male) | Arabic coffee, 35 AED | Made a seller account, uploaded a photo (background removed automatically), wrote one line, accepted the terms, published |
| 15 Dec 2026 | University student (female) | Bo Ma'an dates, 35 AED | Made a seller account, uploaded a photo, typed only "تمر بو معان ب 35 درهم"; AI wrote the full Arabic and English listing; live in about two minutes |

Both test listings are on https://dhafra-souq.onrender.com. The other products in the souq are a simulation (sample sellers and products) so visitors can try ordering.

## Tester feedback

| Date | Tester (role only) | What they said | What we changed |
| --- | --- | --- | --- |
| 15 Dec 2026 | University student (male) | Easy to move around, not complicated. Liked most that the photo background was removed so the product stands out. Will make selling easier for many people. | An earlier photo on a table kept its background, so we added an on-device AI model that removes any background, with a "keep background" button. |
| 15 Dec 2026 | University student (female) | Simple and beautiful, needs no changes. Liked that one short sentence became a full listing. | She got "wrong password" after a server restart, so we added "Forgot password" with a 6-digit code, "Change password" and clearer sign-in messages. |

## Next

- A permanent database, so accounts and products survive server restarts on the free plan.
