# Resource-Centric Task-Based Quantum Network Control

**arXiv:** [https://arxiv.org/abs/2605.03336](https://arxiv.org/abs/2605.03336)

## Authors
- **A. Pirker** (Quantum Network Design GmbH)
- **R. J. Hayek** (Argonne National Laboratory)
- **A. Kolar** (Argonne National Laboratory; University of Chicago)
- **I. Kadota** (Northwestern University)
- **J. Chung** (Argonne National Laboratory)
- **R. Kettimuthu** (Argonne National Laboratory)

## Abstract
For the last decade, layered stacks have dominated
the way of reasoning about architectures for quantum networks.
However, layered architectures impose stringent design and tim-
ing constraints on quantum networks, adding additional latency
to the time required to serve an entanglement generation request.
Moreover, increasing delays from the layered approach to net-
work control causes degradation of state, effectively minimizing
achievable fidelities. In this work we simulate a resource-centric,
task-based approach to quantum network control by utilizing a
centralized controller. Using the SeQUeNCe quantum network
simulator, we implement the centralized controller which tracks
quantum memory availability across all nodes, and schedules
objectives in an offline fashion using a priority-based scheduler.
We evaluate the performance of this controller on multiple
topologies (bottleneck, grid, star, caveman) of significant scale,
with varying reservation patterns; thereby we demonstrate the
viability of the resource-centric task-based quantum network
control framework for scaling. Our simulation results show
that the caveman and grid topologies have a higher fraction of
delivered requests with low delay compared to the star topology,
but with a higher fraction of highly delayed requests as well.
Furthermore, we find a linear shift of the CDFs in terms of queue
size for all topologies depending on the reservation delay. More
interestingly, we conclude that the CDFs of priority queues for the
star topology converge fast into saturation for increasing request
arrival rates, demonstrating together with the other results that
the framework is robust for high load scenarios in quantum
networks.