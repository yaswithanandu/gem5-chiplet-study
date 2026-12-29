import os
from m5.params import *
from m5.objects import *
from topologies.BaseTopology import SimpleTopology


class Chiplet(SimpleTopology):
    description = "Chiplet"

    def __init__(self, controllers):
        self.nodes = controllers

    def makeTopology(self, options, network, IntLink, ExtLink, Router):
        num_cores = options.num_cpus
        num_ccds = int(os.environ.get("CCDS", "2"))
        d2d_lat = int(os.environ.get("D2D_LAT", str(options.link_latency)))
        d2d_width = int(os.environ.get("D2D_WIDTH", "0"))   # 0 = same width as routers
        l2_on_iod = os.environ.get("L2_ON_IOD", "0") == "1"
        assert num_cores % num_ccds == 0
        cpc = num_cores // num_ccds          # cores per chiplet
        iod = num_cores                      # router id of the I/O die

        routers = [Router(router_id=i, latency=options.router_latency)
                   for i in range(num_cores + 1)]
        network.routers = routers

        # Attach controllers: L1 + L2 bank i -> core router i; directories -> IOD
        link_id = 0
        ext_links = []
        l1 = l2 = 0
        for n in self.nodes:
            name = type(n).__name__
            if "L1Cache" in name:
                r = l1 % num_cores; l1 += 1
            elif "L2Cache" in name:
                r = iod if l2_on_iod else l2 % num_cores; l2 += 1
            else:
                r = iod
            ext_links.append(ExtLink(link_id=link_id, ext_node=n,
                                     int_node=routers[r],
                                     latency=options.link_latency))
            link_id += 1
        network.ext_links = ext_links

        int_links = []
        def connect(a, b, lat, width=0):
            nonlocal link_id
            for s, d in ((a, b), (b, a)):
                kw = dict(width=width, src_serdes=True, dst_serdes=True) if width else {}
                int_links.append(IntLink(link_id=link_id, src_node=routers[s],
                                         dst_node=routers[d], latency=lat, weight=1, **kw))
                link_id += 1

        for c in range(num_ccds):
            base = c * cpc
            for k in range(cpc - 1):                   # chain inside the chiplet
                connect(base + k, base + k + 1, options.link_latency)
            connect(base, iod, d2d_lat, d2d_width)     # die-to-die link to the IOD
        network.int_links = int_links
