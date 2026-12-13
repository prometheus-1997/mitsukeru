# Security and deployment hygiene

Never commit real API keys, cloud configuration, access or preview tokens, session identifiers, private studies, local service-account records or credentials. Use environment variables or the deployment provider's secret store. The public code and reusable container files do not need account-specific operational scripts.

## If a credential was committed

1. Revoke or rotate it with the issuing provider immediately, even if the file has since been deleted.
2. Update the deployed service's secret store and verify operation.
3. Review account activity and billing.
4. Remove sensitive content from Git history and coordinate cleanup of other refs, clones and caches as appropriate. A normal deletion commit does not erase earlier commits.

Use the repository's security reporting options or contact the repository owner privately. Do not post credential values or private deployment details in public issues or pull requests.

## Local configuration

Keep private operational scripts and records in an untracked `private/` directory or a separate private repository. Keep local runtime state and study records outside the source checkout. The reusable Docker build files remain in `deployment/daytona/`; actual cloud account credentials and deployment configuration must be supplied separately.
