# force-directed NBAD

Network behavior anomaly detection model using force based graph simulation.

## Main idea

The traffic of the CICIDS2017 dataset is cut into time windows of one minute. A window holds every flow (one conversation between two hosts) that started inside that minute, for example from 10:00:00 up to 10:00:59, and becomes one graph. Each IP address is a node, and two nodes are joined by an edge if they exchanged at least one flow during that minute.

Each graph is then treated as a physical system and relaxed with the Fruchterman-Reingold model until its forces balance. The energy left in the layout at that point gives one number per minute. The hypothesis was that an attack changes who talks to whom, and that the change would show up as an unusual energy compared with minutes of benign traffic. Learning what normal looks like from benign traffic only, and flagging what differs, is a form of novelty detection.

## Model

| Force | Acts between | Size | Effect |
|---|---|---|---|
| Repulsion | every pair of nodes | $k^2 / d$ | pushes them apart, like electric charges |
| Attraction | connected nodes | $d^2 / k$ | pulls them together, like a spring |
| Gravity | each node and the center | $g\,r$ | keeps separate groups from drifting away |

Where $d$ is the distance between two nodes, $r$ is the distance to the center, and $k$ is the ideal distance between nodes, which shrinks as the graph grows. Without gravity, two connected nodes on their own settle exactly at distance $k$, where the spring and the repulsion cancel. The gravity term is borrowed from ForceAtlas2.

There is no mass or velocity in the simulation. At every iteration each node takes a small step in the direction of its total force, and the simulation stops when the largest force left on any node is close to zero. Each force is the downhill slope of an energy, so every step lowers the energy of the layout, and the equilibrium is the bottom of an energy valley. The energy at that point is the measurement.

## Example

![Force-directed layout of one minute of benign CICIDS2017 traffic, with the energy and residual force curves](docs/figures/monday_1000.gif)

One minute of benign traffic (Monday, 10:00) with 277 hosts settling into equilibrium. Each dot is an IP address, drawn larger the more hosts it talks to, and each gray line is an edge. On the right, the same run as numbers: how far the energy still is above its final value, and the largest force left on any node, which has to fall below the dashed line before the simulation stops. The iteration counter counts steps of the calculation, not time; the whole animation is the same minute of traffic.

## Results

The simulation converges on real traffic, the energy falls at every iteration, and the tests check the forces against the energy they come from. The question was whether its energy is a useful detector, and that took two steps.

**The attacks in the dataset do not change the graph.** Friday's port scan and DDoS are each thousands of flows between a single pair of hosts, because the attackers sit behind a firewall that rewrites their address. A graph that joins two hosts once, however much they talk, looks the same with or without them. So the attacks were injected instead: synthetic ones that do change who talks to whom, added to benign Monday minutes in sizes from 5 to 160 new edges.

![One benign minute as each of the three injected attacks grows from 5 to 160 edges, with the energy score and a plain count score drawn below each layout](docs/figures/injection_growth.gif)

Three shapes cover the cases: a new star (a scanner sweeping unused addresses), a grown hub (many new sources hitting a busy host, as in a DDoS), and cross links (a scanner reaching hosts that are already there). The animation shows one benign minute as each attack grows, in black, and the layout relaxing after every step. Below each layout, the energy score (black) is drawn next to the plain count that sees that shape best (gray). A score beyond the dashed lines at ±2 is flagged. It is an illustration of a single minute; the evidence is the chart further down.

**The energy mostly counts hosts.** At equilibrium it is about 0.104 per host, whatever the edges are. So a straight line of energy against the number of hosts is fitted on benign minutes, and each minute is scored by its distance from that line, measured in units of the usual benign scatter. Plain counts of the graph (edges, largest degree, nodes outside the main connected piece) are scored the same way, so the comparison is fair.

![Fraction of attacked minutes flagged by each measurement, for each attack shape and size](docs/figures/injection_study.png)

Each point is the share of attacked minutes flagged at that attack size (10 minutes, each simulated with 3 random seeds). The percentage in the legend is the share of untouched benign minutes flagged by mistake.

The energy does react, but late: it needs about 80 new edges to flag half of the attacked minutes, and in every shape a plain count reacts as early or earlier. The reason is that four plain counts predict the benign energy almost exactly. The energy at equilibrium is a faithful summary of the structure of the graph, which is exactly why it adds little to a detector that can already count.

## Current status

Finished for the course. The simulation is correct and tested, and the total energy was measured as a detector: it responds to attacks that change the graph, but it is not better than counting. A local measurement, such as which host sits out of place in the layout, is untested.

## Usage

```bash
git clone https://github.com/adlune/force-directed-NBAD.git
cd force-directed-NBAD
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The data comes from [CICIDS2017](https://www.unb.ca/cic/datasets/ids-2017.html). Download **GeneratedLabelledFlows.zip** and copy the CSV files from its **TrafficLabelling** folder into **data/raw/**. These CSV files keep the IPs and the timestamps, which the model needs.

```bash
python -m pytest                # tests
python src/visualizer.py        # example figures and animations in results/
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
