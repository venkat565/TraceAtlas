# Canary rollout
Canary deployments send 5 percent of traffic to the new version for ten minutes. The release owner watches latency and error rates.

## Rollback
Rollback is mandatory if the error rate exceeds 2 percent for three consecutive minutes. The release owner restores the previous image and records the deployment ID.
