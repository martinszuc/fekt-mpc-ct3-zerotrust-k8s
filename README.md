# Zero-trust access control in Kubernetes

What does each zero-trust layer in Kubernetes protect against, and what does it cost?

A controlled experiment on a 3-node cluster. Each configuration adds one control; each attack maps to a threat and its result is saved as evidence.

`Kubernetes (k3s)` · `Cilium` · `WireGuard` · `Istio` · `Bookinfo` · `fortio` · `iperf3`

Semester project for MPC-CT3 (Information Security 3) at FEKT, Brno University of Technology, 2026. Author: Martin Szüč. The report and slides are in Slovak, so the figures below carry Slovak labels. The project is finished and the repository is archived.

---

## Key findings

- **No single layer is enough.** Each one stops a different attack.
- **Segmentation is the cheap baseline.** Default-deny NetworkPolicy in eBPF stops lateral movement and token abuse with no overhead the measurement could resolve.
- **Node encryption vs. mesh mTLS.** WireGuard hides everything on the node link, metadata included, but authenticates nodes only. mTLS gives every service an identity and blocks pods outside the mesh, but pod IPs, ports and DNS stay readable.
- **Authentication is not authorization.** A pod in the mesh with another ServiceAccount passes mTLS; only the L7 policy stops it.
- **A valid identity beats every layer.** A compromised service or a pod started with a stolen ServiceAccount looks like the real service. That needs admission control, not network controls.
- **The sidecars are the main cost.** +0.38 ms per cross-node call, about +3 ms through the app for the full mesh and +200–220 MiB per worker node. WireGuard adds only 0.06 ms per call but uses 2.6× more CPU per Gbit/s.

## Results at a glance

🔴 attack succeeds · 🟢 attack blocked

| Attack | Baseline | Segmentation | Node encryption | Mesh mTLS | L7 authorization |
|---|:-:|:-:|:-:|:-:|:-:|
| Lateral movement | 🔴 | 🟢 | 🟢 | 🟢 | 🟢 |
| Network sniffing, content | 🔴 | 🔴 | 🟢 | 🟢 | 🟢 |
| Network sniffing, metadata | 🔴 | 🔴 | 🟢 | 🔴 | 🔴 |
| Identity spoofing, outside the mesh | 🔴 | 🔴 | 🔴 | 🟢 | 🟢 |
| Identity spoofing, other ServiceAccount | 🔴 | 🔴 | 🔴 | 🔴 | 🟢 |
| Identity spoofing, stolen ServiceAccount | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 |
| Unauthorized operation | 🔴 | 🔴 | 🔴 | 🔴 | 🟢 |
| Compromised service | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 |
| Token abuse | 🔴 | 🟢 | 🟢 | 🟢 | 🟢 |

Node encryption is a side branch: the mesh columns build on segmentation, not on WireGuard. 70 automated checks (55 attacks, 15 controls), all matching the hypotheses; every block is backed by evidence (Hubble drop, connection reset or HTTP 403).

## Testbed

![Testbed: three VMs on one host, Bookinfo spread so every call crosses nodes](docs/img/testbed.png)

Three Lima VMs (1 control plane, 2 workers, 4 vCPU / 8 GiB each) joined by socket_vmnet. Pods are pinned so every application call crosses the node link, where the sniffing attack captures traffic.

## What an attacker on the node link sees

![Packet layout without protection, with WireGuard and with mTLS](docs/img/sniff-view.png)

WireGuard encrypts the whole pod packet. mTLS encrypts the TCP payload only, so pod IPs and ports (and DNS) stay readable and the call graph can be rebuilt from one capture.

## Overhead

![p50 latency per configuration: same node, across nodes, through the app](docs/img/latency-p50.png)

p50 latency at constant load (2000 req/s between pods, 100 req/s through the app), median of 5 rounds, whisker min–max.

![Throughput, CPU per Gbit/s and sidecar memory](docs/img/throughput-cpu-memory.png)

Between nodes the link caps throughput at about 1.36 Gbit/s, so CPU per Gbit/s is the fair comparison.

![Where latency is added on one cross-node call](docs/img/latency-path.png)

| Control | Measured cost |
|---|---|
| NetworkPolicy (eBPF) | below resolution (±0.1 ms between pods, ±1 ms through the app) |
| WireGuard | +0.06 ms per call, +1.3 ms through the app, −12 % throughput, 2.6× CPU per Gbit/s |
| Sidecars (mesh without mTLS) | +0.38 ms per cross-node call, max rate 26 400 → 10 800 req/s, +120–170 MiB per worker node |
| mTLS in the proxy | below resolution per call, +2.0 ms through the app (a new TLS handshake to MongoDB per request) |
| L7 authorization | below resolution |

A difference counts as detected only if it has the same sign in every round and repeats with the configuration order reversed. The VMs share one laptop, so only relative differences are meaningful. Details: [`results/bench/RUNLOG.md`](results/bench/RUNLOG.md).

## Automation

![Pipeline: cluster, app, then for each configuration switch, attack, collect evidence; finally measure and plot](docs/img/tool-pipeline.png)

## Configurations

```
Baseline ──► Segmentation ──┬──► Node encryption
                            └──► Mesh mTLS ──► L7 authorization
```

| Configuration | Adds | Make target |
|---|---|---|
| Baseline | Cilium, no policies | `make s0` |
| Segmentation | default-deny NetworkPolicies, no SA tokens mounted | `make s1` |
| Node encryption | Cilium WireGuard between nodes | `make s2a` |
| Mesh mTLS | Istio sidecars, mTLS `STRICT` | `make s2b` |
| L7 authorization | Istio AuthorizationPolicy (allow-nothing + call graph) | `make s3` |
| Mesh without mTLS | sidecars, mTLS `DISABLE` (measurement only) | `make s2b-plain` |

## Quick start

Tested on macOS, Apple Silicon. Needs ~12 vCPU and 24 GB RAM free for the VMs.

**1. Install tools**

```bash
brew install lima socket_vmnet kubectl helm cilium-cli hubble fortio iperf3 wireshark jq yq
```

**2. One-time socket_vmnet setup** (sudo, nothing runs at login)

```bash
sudo mkdir -p /opt/socket_vmnet/bin
sudo install -o root -g wheel -m 0755 "$(brew --prefix)/opt/socket_vmnet/bin/socket_vmnet" /opt/socket_vmnet/bin/socket_vmnet
limactl sudoers > /tmp/etc_sudoers.d_lima
sudo install -o root -g wheel -m 0444 /tmp/etc_sudoers.d_lima /etc/sudoers.d/lima
```

**3. Run everything**

```bash
make reproduce
```

Deletes any existing VMs, rebuilds the cluster, deploys the app and runs the attack tests in every configuration (`KEEP=1` reuses the cluster).

## Commands

| Command | Does |
|---|---|
| `make up` / `make down` | create / delete the 3 VMs with k3s and Cilium |
| `make status` | VMs, nodes, Cilium health |
| `make app` | deploy Bookinfo into `bookinfo` |
| `make s0` … `make s3` | switch configuration |
| `make test` | attack tests against the current configuration |
| `make bench` | benchmarks (`QUICK=1` for a 10 min smoke run) |
| `make plot` | summary CSVs and figures |
| `make demo` | terminal recording of the attacks (needs `vhs`) |

> [!NOTE]
> `make up` and `make app` reset the base config. Run the configuration target again afterwards.

> [!IMPORTANT]
> Scripts only use `.kube/config` in this repo. For your own kubectl: `export KUBECONFIG=$PWD/.kube/config`

## Where things are

| Path | Content |
|---|---|
| [`infra/`](infra/) | VM sizing, pinned versions, cluster bootstrap |
| [`manifests/`](manifests/) | demo app and the defenses of each configuration |
| [`tests/`](tests/) | one attack script per attack |
| [`bench/`](bench/) | fortio and iperf3 runners |
| [`results/`](results/) | `attacks.csv`, packet captures, benchmark data |
| [`scripts/`](scripts/) | aggregation and plotting |
| [`docs/`](docs/) | threat model, versions, tests, other platforms |

## More

- [Attack tests and benchmarks in detail](docs/tests-and-benchmarks.md)
- [Linux, Windows, kind and own clusters](docs/other-platforms.md)
- [Threat model](docs/threat-model.md) · [Versions](docs/versions.md)
