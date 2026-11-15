# force-directed NBAD

Network behavior anomaly detection model using force based graph simulation.

## Main idea

Raw data is processed so each graph visualization is a time window (1 minute each). The model treats IP addresses as nodes, and two hosts that exchanged at least one flow are joined by an edge. This is laid out with the Fruchterman-Reingold model and relaxed until its forces balance and it reaches convergence.

## Model

```math
\begin{aligned}
F_{\text{repulsion}} &= \frac{k^2}{d} && \text{acts between every pair of nodes} \\[4pt]
F_{\text{attraction}} &= \frac{d^2}{k} && \text{acts between connected nodes} \\[4pt]
F_{\text{gravity}} &= g\,r && \text{acts between each node and the center}
\end{aligned}
```

Where $d$ is the distance between two nodes, $r$ is the distance to the center, and $k$ is the ideal distance between nodes. The *gravity* term, borrowed from ForceAtlas2, keeps hosts that do not communicate with the rest of the network from drifting apart and affecting convergence.

### Equilibrium as an energy valley

There is no mass or velocity in the simulation. At every iteration each node simply takes a step in the direction of its force. Each force is minus the slope of an energy, so every step goes downhill, and the simulation is a form of gradient descent on the energy of the layout. Equilibrium, where every force is zero, is the bottom of a valley. Each node's step is scaled to how sharply the energy curves around it, which keeps the descent stable for busy hubs and single-link leaves alike.

![Energy landscape of one node linked to two fixed nodes, with the steps of the simulation descending into a valley](docs/figures/energy_valley.png)

The example has two valleys with a saddle point between them. The energy of a real window has many valleys, so different starting layouts can settle in slightly different equilibria.

The hypothesis was that attacks change the shape of the traffic, and that the change shows up in the physics as a different energy at equilibrium. Measuring that energy on benign traffic and flagging the minutes that deviate from it is a form of novelty detection.

## Example

![Force-directed layout of one minute of benign CICIDS2017 traffic, with the energy and residual force curves](docs/figures/monday_1000.gif)

One minute of benign traffic (Monday, 10:00) with 277 hosts settling into equilibrium.

## Results

The simulation converges on real traffic, the energy falls at every iteration, and the tests check the forces against the energy they come from. The question was whether its energy is a useful detector, and that took two steps.

**The attacks in the dataset do not change the graph.** Friday's port scan and DDoS are each thousands of flows between a single pair of hosts, because the attackers sit behind a firewall that rewrites their address. A graph that joins two hosts once, however much they talk, looks the same with or without them. So the attacks were injected instead: synthetic ones that do change who talks to whom, added to benign Monday minutes in sizes from 5 to 160 new edges.

![One benign minute as each of the three injected attacks grows from 5 to 160 edges, with the energy score and a plain count score drawn below each layout](docs/figures/injection_growth.gif)

Three shapes cover the cases, since the graph has no direction: a new star (a scanner sweeping unused addresses), a grown hub (a DDoS on a busy host), and cross links (a scan that reaches live hosts). The animation shows one benign minute as each attack grows, in black, and the layout relaxing after every step. It is an illustration of a single minute; the evidence is the chart further down.

**The energy mostly counts hosts.** At equilibrium it is about 0.104 per node, whatever the edges are. To compare minutes of different sizes, a straight line against the number of nodes is fitted on benign minutes, and each minute is scored by its distance from that line. A score beyond ±2 is flagged. Plain counts of the graph (edges, largest degree, nodes outside the main connected piece) get the same treatment, so the comparison is fair.

![Fraction of attacked minutes flagged by each measurement, for each attack shape and size](docs/figures/injection_study.png)

The energy does react, and in a direction that depends on the shape: cross links stretch the springs and raise it, while a separate star is relaxed and lowers it. But it reacts late, at about 80 new edges, and in every shape a plain count reacts first. The reason is that four plain counts predict the benign energy almost exactly (R² = 0.9994). The energy at equilibrium is a faithful summary of the structure of the graph, which is exactly why it adds little to a detector that can already count.

So the model is sound as a simulation and its sensitivity is measured, but the total energy is not a better detector than counting. What remains untested is a local measurement: which host is out of place in the layout.


## Usage

```bash
git clone https://github.com/adlune/force-directed-NBAD.git
cd force-directed-NBAD
python -m venv .NBAD
.NBAD\Scripts\activate          # macOS or Linux: source .NBAD/bin/activate
pip install -r requirements.txt
```

The data comes from [CICIDS2017](https://www.unb.ca/cic/datasets/ids-2017.html). Download **GeneratedLabelledFlows.zip** and copy the CSV files from its **TrafficLabelling** folder into **data/raw/**. These CSV files keep the IPs and the timestamps so it's necessary for running the model.

```bash
python -m pytest                # tests
python src/visualizer.py        # example figures and animations in results/
python src/energy_valley.py     # the energy valley figure above
python src/run_windows.py data/raw/Monday-WorkingHours.pcap_ISCX.csv --start 10:00 --end 11:00
```

The last command simulates every minute between 10:00 and 11:00 and writes one row of measurements per minute to **results/windows.csv**.

The injection study is three more commands. The first runs 774 simulations (about half an hour on 4 cores), the second prints the table and draws the chart of the Results section, and the third makes the animation.

```bash
python src/injection_study.py data/raw/Monday-WorkingHours.pcap_ISCX.csv
python src/injection_report.py results/injection_study.csv
python src/injection_animation.py results/injection_study.csv data/raw/Monday-WorkingHours.pcap_ISCX.csv
```

## About

Made by Adrian Lara (contact@adrianlara.dev). 

This project was developed as a part of a Modeling and Simulation course, under the [MIT License](LICENSE).

Development was assisted by Claude Code (Anthropic) as a collaborative learning tool; all code and documentation were reviewed by the author.

### References

1. Fruchterman, T. and Reingold, E. (1991). "Graph drawing by force-directed placement." *Software: Practice and Experience*, 21(11), 1129-1164.
2. Jacomy, M., Venturini, T., Heymann, S. and Bastian, M. (2014). "ForceAtlas2, a Continuous Graph Layout Algorithm for Handy Network Visualization Designed for the Gephi Software." *PLoS ONE*, 9(6), e98679.
3. Tolle, J. and Niggemann, O. (2000). "Supporting intrusion detection by graph clustering and graph drawing." *Proc. RAID 2000*, LNCS 1907.
