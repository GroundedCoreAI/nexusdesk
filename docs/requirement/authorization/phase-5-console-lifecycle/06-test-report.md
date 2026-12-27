# Phase 5 · Authorization console lifecycle — Test report

> Status: Local verification completed. Executed 2026-12-12 against the feature branch on integration 778510b.

| Check | Result | Evidence |
|---|---|---|
| Standard Quickstart startup | Pass | Standard Quickstart loaded 12 libraries, eight Skills and the existing four Tool grants. Two protected demo libraries were enrolled. There were zero user-defined business roles at startup. |
| PostgreSQL compatibility | Pass | Revision 0099 applied on fresh databases and upgraded a database at revision 0098 with an active built-in role grant. The existing grant retained its role and active status. |
| Business roles and Knowledge decisions | Pass at the HTTP boundary | Dedicated Quickstart accepted a role, one assignment, library enrollment and READ and SEARCH policies. Both Operators initially received no hits. After granting access only the assigned Operator received the allowed result. Restricted direct reading was withheld. Removing the assignment removed the permitted result in the original authenticated session. |
| Tool and Skill exact-release enforcement | Pass in PostgreSQL integration | The reviewed query Skill integration test passed with built-in and business role subjects. The business role case removed the built-in Tool allow, confirmed denial, added the exact Tool grant, observed one handler call, and confirmed withdrawal in the same session. |
| Existing authorization regression | Pass | Eleven focused PostgreSQL tests passed. Covered Quickstart seed upgrade, Knowledge ACL and protected history replay. |
| Frontend static checks | Pass | TypeScript, i18n parity across four locales and the production build passed. |
| Browser Knowledge lifecycle | Pass | The Playwright scenario invited two Operators, created a business role, assigned only one member, created and published a library with two documents, configured allow and explicit deny, and verified removal in the same member session. |
| Browser Tool and Skill lifecycle | Pass | The Playwright scenario created a business role and a reviewed Skill draft in the UI, validated and published the Skill, and added exact grants in the console. The member received a Skill denial before authorization, invoked the Tool with both grants, then received a denial again after the Skill grant was revoked. An explicit business-role Tool deny blocked invocation despite the seeded Operator allow. Revoking that deny restored invocation. The allowed Tool returned the expected business-level not-found response for an unknown synthetic ticket ID. Demo model and employee prerequisites were created by the test harness. |
| Administrative boundary | Pass | Unknown workspace and non-administrator management reads and writes returned 403 in dedicated Quickstart. |
| Authorization check selectors | Pass | Browser verification selected a searchable library by name, withheld the protected library from the unassigned member, filled both query examples, and selected the released Skill with its current version before executing the existing grant and revocation scenarios. |

> Revision: 2026-12-12, workspace and Connector refinement.

| Test | Result | Evidence |
|---|---|---|
| P5-IT-05 | Pass | Playwright verified four tabs and Connector grant creation and revocation against mocked API responses. The PostgreSQL integration verified the real workspace and Connector routes and the Knowledge overview. |
| P5-IT-06 | Pass | PostgreSQL Skill worker cases verified Tool and Connector mediation for platform and business roles. The protected Knowledge case revoked Connector access between retrieval and model disclosure and observed zero protected payloads sent after the revocation. |
| P5-CM-03 | Pass | Alembic reached revision 0100 on a fresh PostgreSQL database. A grant in a different workspace did not affect the default workspace. Existing Tool authorization worked before Connector policy activation. |

The focused backend run passed 26 cases. Both browser cases passed. Ruff, TypeScript, the four locale catalogs, and the Vite production build passed. Browser verification used a local development server with HTTP mocks. Runtime verification used a separate PostgreSQL container and ASGI integration clients.
