---
title: "Stability"
canonical: https://tenzir.com/docs/reference/stability
source: https://tenzir.com/docs/reference/stability.md
section: "Docs"
---

# Stability

> Every reference page states how far you can rely on what it describes, so you know before you build on an operator, a command, or an API whether its interface may still change. This page defines the stability levels and how we change an interface at each level.

Every reference page states how far you can rely on what it describes, so you know before you build on an operator, a command, or an API whether its interface may still change. This page defines the stability levels and how we change an interface at each level.

## Levels

A badge next to the title of a reference page shows its level:

| Level      | What you can rely on                                                                                                                                                                   |
| ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Evolving   | Ready to use. Its names, options, behavior, and output may change or go away in any release. The [changelog](https://tenzir.com/changelog.md) describes what changed.                  |
| Stable     | Ready to use. Breaking changes are [announced](stability.md#breaking-changes-to-stable-interfaces) at least three months ahead, with few exceptions. |
| Deprecated | Scheduled for removal. The page names a replacement if there is one.                                                                                                                   |

A level can also apply to a part of a page, such as a single option of an operator. An option marked Deprecated is scheduled for removal even when its operator is Stable, and an option marked Evolving may still change while the rest of the page is Stable.

A breaking change makes something that worked before fail or produce a different result. Examples are removing or renaming an operator, a function, an option, a command, or a field, and changing a default. Adding an operator, a function, an optional argument, or a field to an output record isn’t a breaking change.

## Breaking changes to Stable interfaces

Before we change a Stable interface in a breaking way, we announce the change at least three months ahead, so you can migrate on your own schedule. The changelog explains how to migrate, and where possible, a pipeline that relies on the old behavior emits a warning. To remove an interface, we mark it as Deprecated for that period.

We may change a Stable interface without notice where we consider it necessary, for example to fix a bug or a security vulnerability, or to follow a change in a service that a connector talks to.

## What the levels don’t cover

The stability levels apply to what the reference describes. They don’t cover:

* Operators, options, flags, and fields that the reference doesn’t describe.
* The wording of diagnostics and log messages.
* The data that deployments and the platform exchange with each other, and the state that a deployment keeps in its object store.
* The [test framework](test-framework.md) and the [ship framework](ship-framework.md), which have releases of their own.

The stability levels describe how we develop Tenzir. They don’t change our [Terms and Conditions](https://tenzir.com/legal/terms-and-conditions.md) or any other agreement you have with us.
