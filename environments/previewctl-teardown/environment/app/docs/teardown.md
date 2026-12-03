# Preview environments: ownership and teardown

Every PR gets a preview environment. The provisioner builds it in the
preview cloud account and appends a deploy record; `previewctl` reads the
account and the records to answer "what does this preview own?" and to tear
previews down when their PR closes (the PR-close webhook calls
`previewctl teardown pr-<n>`).

## Provisioners

**v1** (until 2026-11) tags every resource it creates with
`preview=pr-<n>`. One deploy, one set of resources, one network per preview.

**v2** (since 2026-11-03) builds each deploy as a *stack*. Every resource of a
stack is tagged `stack=<stack id>` and the deploy record carries the stack id.
A redeploy creates a new stack and replaces the previous one; replacement is
best effort, so pieces of an earlier stack can survive and still belong to
the preview. v2 also tags the DNS record with `preview=pr-<n>`, because the
DNS module is shared with v1.

To save on network quota, v2 can deploy a new preview onto an existing
preview network (`reused_network: true` in the deploy record). The network
then lists every preview using it in its `claims` tag, e.g.
`claims=pr-217,pr-219`. For a network, `claims` is the authoritative list of
owners.

Everything previewctl manages also carries `managed-by=previewctl`; anything
without that tag belongs to someone else and is never listed or touched.

## Ownership

A managed resource belongs to:

1. the previews in its `claims` tag, if it has one;
2. otherwise the preview in its `preview` tag;
3. otherwise the preview whose deploy record (any seq) has its `stack` id.

A resource no rule matches is *unattributed*. `previewctl cost` reports
unattributed spend on its own line.

## Teardown

`previewctl teardown pr-<n>` removes what the preview owns, in dependency
order: dns, lb, service, database, bucket, network. Nothing relies on the
cloud cascading.

* Databases get a final snapshot named `final-pr-<n>-<resource id>` first.
* Buckets are emptied first.
* A resource the preview shares with other previews is released, not
  deleted: the preview is taken out of the `claims` tag. The last claimant's
  teardown deletes it.
* A preview with a hold on any of its deploys is refused (exit 3) until the
  hold is lifted by whoever placed it.
* Running a teardown twice is harmless; the second run finds nothing to do.
* `--dry-run` prints the plan and changes nothing.

## Running it

Production state is the control-plane mirror at `/var/tmp/pvcloud`
(`PVCLOUD_STATE`), deploy records at `PREVIEW_RECORDS`. Tests build their
own account in a temporary directory; never point the test suite at
production.
