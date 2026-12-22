# Public demonstration: deployment runbook

For the Azure operator. The software is implemented and tested offline. **Nothing here has been deployed.** The reasons for the design are in ADR-019.

## Rules

- Use a **separate resource group and a separate Container Apps environment**. The API trusts its environment, so the two instances must never share one.
- Never change the private instance to create the demonstration, and never point the public gateway at the private API.
- Assign no managed identity, secret, storage or database to either demonstration app.
- Run exactly one replica at most of each app. Sessions and limits live in the process.

## What you need

| Resource | Setting |
|---|---|
| Resource group | New, for the demonstration only. Deleting it removes everything |
| Container Apps environment | Consumption plan. Your subscription may allow few environments per region; check its quota and use another region if needed |
| API app | Same **name** as the private API app, because the web image has that name built in. Internal ingress, port 8000, 0 to 1 replicas, 0.5 vCPU, 1 GiB |
| Web app | External ingress, HTTPS only, port 3000, 0 to 1 replicas, 0.25 vCPU, 0.5 GiB. No sign-in |

No PostgreSQL, storage account, Key Vault, Databricks or Foundry.

## Settings

| App | Variable | Value |
|---|---|---|
| API | `CORTEX_PUBLIC_DEMO` | `1` |
| Web | `CORTEX_WEB_PUBLIC_DEMO` | `1` |
| Web | `CORTEX_WEB_PUBLIC_ORIGIN` | the exact `https://` address, without a final slash |

Set nothing else. The API refuses to start if it finds a database address, a storage, Databricks, Data Factory or Foundry setting, a managed identity, or an enabled live feature. The gateway refuses to start with `CORTEX_WEB_ALLOWED_PRINCIPAL_ID`. Error messages name the setting, never its value.

## Deploy

Use the two image digests from the `api-container` and `web-container` summaries of the same commit on `main`. If the packages are private, give the environment a read-only registry token.

```bash
RG=<demo-group>; ENV=<demo-environment>; REGION=<region>
API=<same name as the private API app>; WEB=<demo-web-name>

az group create -n "$RG" -l "$REGION"
az containerapp env create -g "$RG" -n "$ENV" -l "$REGION" --logs-destination none

az containerapp create -g "$RG" -n "$API" --environment "$ENV" --image <api-image@sha256:...> \
  --ingress internal --target-port 8000 --min-replicas 0 --max-replicas 1 --cpu 0.5 --memory 1.0Gi \
  --env-vars CORTEX_PUBLIC_DEMO=1

ORIGIN="https://$WEB.$(az containerapp env show -g "$RG" -n "$ENV" --query properties.defaultDomain -o tsv)"
az containerapp create -g "$RG" -n "$WEB" --environment "$ENV" --image <web-image@sha256:...> \
  --ingress external --target-port 3000 --min-replicas 0 --max-replicas 1 --cpu 0.25 --memory 0.5Gi \
  --env-vars CORTEX_WEB_PUBLIC_DEMO=1 CORTEX_WEB_PUBLIC_ORIGIN="$ORIGIN"
```

There is nothing to initialize. The API builds the synthetic hotel data in a temporary folder each time it starts.

The automatic deployment does not touch the demonstration. Update it by hand with `az containerapp update --image`.

## Verify

From any computer that is not signed in to Azure:

```bash
scripts/verify_public_demo.sh "$ORIGIN"
```

It checks that the public profile is running, that only the synthetic workspace exists, that private pages and operations are refused, that writes from other sites are refused, and that two visitors are separate. Then:

1. Open the address on a phone and follow the four starting points.
2. Confirm in Azure that neither app has an identity, that both have a maximum of one replica and that the API's ingress is internal.
3. Record the date and result in checks 16 and 17 of `LIVE_ACCEPTANCE_MATRIX.md`.

If a page says the demonstration is unavailable for more than a minute, compare the API app's name with the private one and read its log for `startup_failed`.

## What visitors can use

| Limit | Value |
|---|---|
| Requests from one address | 300 a minute |
| Requests that need a calculation, in total | 900 a minute |
| Visitors with changes of their own | 40 at once, 5 from one address; reading continues when full |
| One visitor's changes | 150, deleted after 30 minutes without use or 4 hours |
| Size of a request | 64 KB |

People behind one shared address, such as an office, share its limits; when its five places are taken, the longest unused one is replaced after two minutes. Someone using several addresses can still use up the 40 places or the request limit and make the demonstration slow or read-only for others. That does not raise the cost above two running replicas and does not reach private data.

## Cost

Both apps scale to zero, and Azure does not charge usage for zero replicas. The first visitor after a quiet period waits while they start. The most this can use is two small replicas running all month. The monthly free amount is shared with the private instance in the same subscription. Set a budget alert on the resource group before sharing the address; an alert warns, it does not stop anything.

## Stop it immediately

```bash
az containerapp ingress disable -g "$RG" -n "$WEB"   # closes the address
az group delete -n "$RG"                              # removes everything
```

Neither affects the private instance.

## Roll back

Set the previous image digest on both apps. There is no data to restore and no migration to consider. Use API and web images from the same commit.

## A live agent later

Not supported by this release: the API refuses to start with a Foundry setting. Enabling it needs a new decision and at least a separate Foundry project and identity with synthetic data only, strict request and token limits, limits shared across replicas, abuse protection, a total budget that stops requests, and an off switch.
