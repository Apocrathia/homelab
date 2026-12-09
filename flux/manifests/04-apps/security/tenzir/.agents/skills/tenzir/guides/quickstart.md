---
title: "Quickstart"
description: "See live security events flow through Tenzir within minutes, from your AI agent, the app, or a terminal."
canonical: https://tenzir.com/docs/guides/quickstart
source: https://tenzir.com/docs/guides/quickstart.md
section: "Docs"
---

# Quickstart

> See live security events flow through Tenzir within minutes, from your AI agent, the app, or a terminal.

The fastest way to understand Tenzir is to watch it work on real data. In a few steps, you get a deployment, feed it a live stream of Zeek and Suricata events from our [`demo` package](https://tenzir.com/product/library/demo.md), look at them, and keep a pipeline running. Each step offers three ways to do it: ask your AI agent via MCP, click through the app, or use a terminal. Pick one, and every step follows it.

1. Create an account at [platform.tenzir.com](https://platform.tenzir.com) and connect the way you want to work.

   * MCP

     Add the platform’s MCP server to your agent, such as Claude Code:

     ```sh
     claude mcp add --transport http tenzir https://platform.tenzir.com/mcp
     ```

     Start Claude Code and run `/mcp`, which opens your browser to sign in.

     No account yet? Your agent can sign up by itself and try Tenzir in a sandbox first, as our guide on [setting up your agent](set-up-your-agent.md#let-your-agent-sign-up-by-itself) shows.

   * App

     Sign in. The app needs no further setup.

   * CLI

     [Install the `tenzir` command](installation.md) with the package manager of your system, then sign in:

     ```sh
     tenzir auth login
     ```

2. Get a deployment to run your pipelines.

   * MCP

     ```prompt
     Create a Tenzir-hosted deployment named quickstart. If my organization can't have one, install the tenzir command with uv, sign me in with tenzir auth login, select my workspace with tenzir use, and run tenzir up quickstart -d.
     ```

   * App

     Open **Deployments**, select **New deployment**, then **Tenzir-hosted**, name it `quickstart`, and select **Start deployment**. Community accounts can run a hosted deployment up to Medium using their free starting credits, or select **Self-hosted** to run on your own machine instead.

   * CLI

     Select your workspace and run a deployment on your machine in the background:

     ```sh
     tenzir use <org>/<workspace>
     tenzir up quickstart -d
     tenzir use quickstart
     ```

3. Add the demo package, which generates live security events.

   * MCP

     ```prompt
     Add the demo package to my configuration, commit it, and deploy it to quickstart.
     ```

   * App

     Open **Packages**, select **Demo**, and select **Add**. Then commit the draft from the top bar.

   * CLI

     ```sh
     tenzir config clone
     cd tenzir-workspace
     test -f package.yaml || echo 'dependencies: {}' > package.yaml
     tenzir package add demo
     tenzir config apply -m 'Add the demo package'
     ```

4. Look at live data.

   * MCP

     ```prompt
     Run demo::zeek | head 10 on quickstart and explain what the events show.
     ```

   * App

     Open **Explorer**, select the `quickstart` deployment, enter `demo::zeek | head 10`, and select **Run**.

   * CLI

     ```sh
     tenzir run -r 'demo::zeek | head 10'
     ```

5. Keep a pipeline running that filters the Suricata stream down to alerts. The `discard` sink drops events after filtering so the pipeline runs without external credentials; in production, replace it with a destination such as `to_splunk`, `to_s3`, or `to_clickhouse`:

   pipelines/suricata.tql

   ```tql
   demo::suricata
   where @name == "suricata.alert"
   discard
   ```

   * MCP

     ```prompt
     Add a pipeline pipelines/suricata.tql to my configuration that reads demo::suricata, keeps events where @name == "suricata.alert", and ends with discard. Commit it and deploy it to quickstart.
     ```

   * App

     Open **Files**, select **Create file**, name it `pipelines/suricata.tql`, enter the pipeline, and commit the draft from the top bar.

   * CLI

     Save the pipeline as `pipelines/suricata.tql` in your clone, then commit and push it:

     ```sh
     tenzir config apply -m 'Add the Suricata alert pipeline'
     ```

6. Check that the pipeline is running and watch alerts flow through it.

   * MCP

     ```prompt
     Check that pipelines/suricata.tql is running on quickstart and show its metrics.
     ```

   * App

     Open **Pipelines** and select `pipelines/suricata.tql` to watch its live **Metrics**. To sample live alerts without stopping the pipeline, open the **Inspect** tab, select **Inspect**, and click between `where` and `discard`.

   * CLI

     Check the pipeline’s state and metrics, then inspect live alerts flowing into `discard` using the channel from `inspect channels`:

     ```sh
     tenzir pipeline list
     tenzir pipeline metrics pipelines/suricata.tql
     tenzir pipeline inspect channels pipelines/suricata.tql
     tenzir pipeline inspect events pipelines/suricata.tql <channel> --limit 5
     ```

You’re in business: a deployment runs a pipeline continuously, and you can inspect its metrics and live events without stopping it.

What just happened

* The [deployment](../explanations/deployment.md) connected to the platform and follows the `main` branch of your configuration. Every commit there reaches it automatically, which is how the package and the pipeline arrived without a separate deploy step.
* Looking at `demo::zeek` ran an **ad-hoc pipeline**: it ran once, showed you its events, and is gone.
* The pipeline in `pipelines/suricata.tql` is a **deployed pipeline**: it keeps running, also after a restart, and exposes live metrics and inspectable event channels. Replace `discard` with a real destination when you are ready to send events onward.

Our explanation of [where pipelines run](../explanations/pipeline.md#where-pipelines-run) compares both kinds.

## Next steps

* [Connect to Tenzir](connect-to-tenzir.md)
* [Onboard a data source](../tutorials/onboard-a-data-source.md)
* [Change configurations](change-configurations.md)
* [Configuration](../explanations/configuration.md)
