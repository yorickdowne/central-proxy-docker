# Overview

Repo containing Traefik and Grafana Alloy, intended for integration with Eth Docker patterned repos. Alloy collects
metrics and logs from every project on the host and forwards them to the metrics store and Loki you configure.

Alloy looks for labels to know what to scrape. For example, to have Alloy scrape metrics on port 6060 with
path /metrics, and collect the container's logs:

```
labels:
  - metrics.scrape=true
  - metrics.path=/metrics
  - metrics.port=6060
  - logs.collect=true
```

`alloy.yml` also runs node-exporter, cadvisor and cmf-docker-metrics, which Alloy scrapes the same way.

Where to forward to is set in two files that `ethd` creates from their samples, and keeps across updates:
- `alloy/prometheus-write.alloy`: metrics. Nothing is sent until you uncomment a target and set its URL
- `alloy/loki-write.alloy`: logs

The `server` label on logs and metrics comes from `LOGS_LABEL` in `.env`. To scrape a target that has no labels, see
`alloy/host-scrape.alloy.sample`; to ship log files from the host, `alloy/extra-logs.alloy.sample`.

To work well with Eth Docker patterned repos, clone this repo into a directory named `traefik` and
use `ext-network.yml` in the repos that are to interface with it.
`git clone https://github.com/CryptoManufaktur-io/central-proxy-docker.git traefik`

For a quick start, install docker-ce with `./ethd install`, then `cp default.env .env`, adjust Traefik variables
inside `.env`, and `./ethd up`

To update Traefik and Alloy, run `./ethd update` and `./ethd up`

# License

Apache v2 license

This is central-proxy-docker v2.0.0
