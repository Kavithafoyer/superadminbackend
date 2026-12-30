# Integration Management deployment handoff

Development is closed after controlled regression testing. Production deployment has not been authorized. Record the approver, date, target environment and outcome for each item below. No credentials belong in this record.

## Operational role permissions

All permission names below use the Django app prefix `CRMSuperAdmin.`. Users must be active, authenticated and assigned to the correct Organization_Id. Preserve existing module access and grant only the actions required.

| Role or operation | Required permissions |
| --- | --- |
| WhatsApp, LinkedIn and email sends | `execute_integrationprovider`. Sending alone requires no credential administration permissions. |
| View masked configuration | `view_integrationcredential` |
| Create or edit WhatsApp and LinkedIn configuration | `view_integrationcredential` plus `add_integrationcredential` or `change_integrationcredential` and `add_integrationprovider` or `change_integrationprovider`, according to which records are new or existing |
| Test a provider through Integration Registry | `execute_integrationprovider`, `view_integrationprovider`, `change_integrationprovider` |
| Refresh LinkedIn tokens | `execute_integrationprovider`, `view_integrationcredential`, `change_integrationcredential`, `change_integrationprovider` |
| Registry administration | Grant the corresponding model's view, add, change or delete permission per action. Related detail screens require view access to included models. |

## Separate production work items

- [ ] **Migration. Awaiting deployment authorization.** Compare the approved release with the target migration history. Review the migration plan and backup before applying it. The repository includes the dependency chain from 0077 through 0084. Review any pending predecessors separately, especially 0083's knowledge base status backfill. Stop for approval if the plan includes unapproved changes. After approved migration, verify 0084 and the execution permission exist.
- [ ] **Role assignment. Awaiting authorization for named roles and organizations.** Record existing grants, apply the approved permission matrix and check effective permissions with a sender and a restricted user. Preserve existing account and credential values.
- [ ] **Live-provider verification. Pending approved migration, grants and test destinations.** Verify the intended active account for each channel. A unique Default label takes precedence when multiple credentials exist. Stop on ambiguity. Verify WhatsApp, LinkedIn and SMTP using approved recipients or a controlled account. Obtain explicit approval before any live post or send. Check that disabled, unauthorized and cross-organization attempts cause no outbound request. Record redacted results separately for each provider.
