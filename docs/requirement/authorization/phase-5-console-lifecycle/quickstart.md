# Authorization in Quickstart

Use the standard Quickstart and existing protected Knowledge opt-in for the full enforcement walkthrough. Quickstart loads its normal sample data. Create new members, roles and libraries alongside the samples to exercise each step. Business roles supplement the three built-in platform roles.

```sh
COMPOSE_PROJECT_NAME=nexusdesk-qa-retain-quickstart-authz \
NEXUSDESK_PORT=46437 NEXUSDESK_MOCK_PORT=46438 \
NEXUSDESK_SEED_KNOWLEDGE_RUNTIME_DEMO=true \
AGENT_EXECUTION_ORCHESTRATOR_ENABLED=false AGENT_EXECUTION_PHASE3_ENABLED=false \
sh nexusdesk quickstart
```

The administrative pages also open with default Quickstart settings. Active protected Knowledge retrieval and reviewed Skill execution require the existing opt-in and the direct ReAct lane shown above. The UI reports whether enforcement is active.

1. Open the Quickstart console and sign in with the documented local administrator. In **System Management → Authorization management → Members**, invite two Operators. Retain each temporary password locally for the corresponding browser session.
2. Open **Authorization management → Roles and permissions → Business roles**. Create a role and assign only one Operator. Use **Configure resource permissions** to open Resource authorization with this role selected. Open the other Operator in a separate browser context to use as the control.
3. Use **Resources → Knowledge** to create a keyword library, upload two short documents with a shared search term and different markers, and publish. In the library detail **Permission management** tab enable protection. Under **Resource authorization → Knowledge**, grant the role READ and SEARCH on the library, then add a document-level DENY for the restricted document. For subsequent administration, use the resource authorization library selector. It includes protected libraries and document titles without exposing their contents. Rule details retain the underlying resource identifiers.
4. Open **System Management → Authorization management → Resource authorization → Knowledge** as each Operator. The assigned Operator selects the library by name, enters the search term from step 3 and sees only the permitted document. The protected library is absent from the unassigned Operator’s selector. Use **Query example** for the bundled returns or vector demo. Remove the first Operator from the business role and refresh the search in that same session.
5. In **Resource authorization → Skill**, create the reviewed Ticket lookup query Skill draft. Test its offline contract from the editor with a synthetic ticket identifier and publish the immutable release. Create and publish a ReAct employee using a chat model profile and the built-in ticket lookup Tool. Grant the role USE on the published Skill. Open **Resource authorization → Connectors**, select the ticket lookup tool and grant the role INVOKE. If you removed the member in step 4, assign that member to the role again.
6. As the assigned Operator, open **Resource authorization → Skill**, select the published employee and Skill, and use the version supplied by the selector. The verifier offers the current reviewed release. Choose the query example or submit a message such as `lookup ticket 00000000-0000-4000-8000-000000000001`. Supply the existing conversation key if validating a real ticket created for that conversation. With an unknown ticket ID, the Tool's business lookup produces a not-found result after successful authorization. Revoke the Skill rule and repeat to verify Skill denial. To also verify Tool denial, apply an explicit Tool deny to the test role before repeating. The demo already includes a built-in Operator allow for ticket lookup, so removing the test role’s Tool allow alone can leave access through the Operator role.

Use the same workspace ID in both console views. **Resource authorization** provides rule history and controls for create and revoke. The effective decision still requires the platform role's baseline capability, exact release and the business object's scope.

The **Resource authorization** page has a verification section in each resource tab. Administrators can open it in a drawer from the selected resource tab. Members use the same tabs to verify the permissions of their signed-in account.

The four resource tabs support subject and status filters. The first three tabs offer a link to the relevant center. The Menu pages tab offers a searchable tree and a compact selector on small screens. The rule list shows release labels for known Skill versions and distinguishes scheduled, active, expired and revoked rules. These labels describe individual rules. Use the signed-in account check to observe the actual runtime decision.


## Page access and connectors

1. In an isolated workspace, open **Resource authorization → Menu pages**. Select Knowledge, choose **Add grant**, select a test member, choose Deny and save. In that member's browser, check the sidebar and try opening `#/knowledge/manage` directly. Both paths should block entry. Open **Menu pages** as the member and select Knowledge to see the winning rule source.
2. Revoke the deny as admin. Refresh the member check to confirm the platform default is restored when no other rule matches. You can also target a platform role or a business role. A deny takes precedence over any matching allow. An allowed menu never grants write permissions. Administrators keep the recovery entry into Authorization management.
3. Under **Connectors**, distinguish the whole built-in connector from each tool in its list. Use a disposable workspace for this step. The first connector policy activates connector enforcement for covered calls, even after revocation. Grant both levels, test with a published employee equipped with the tool, deny that tool, then revoke the deny and finally the connector allow. Confirm success, denial, success and denial in that order. Check other applicable rules if your results differ.
