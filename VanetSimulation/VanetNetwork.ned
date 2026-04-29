// =============================================================================
// VANET Network Topology Definition
// =============================================================================
// Defines a configurable mobile ad-hoc network with:
//   - Parameterized number of mobile nodes (default: 25)
//   - IEEE 802.11 wireless communication via Ieee80211ScalarRadioMedium
//   - Automatic IP addressing via Ipv4NetworkConfigurator
//   - Flexible node type selection (switch between AodvRouter, etc. via config)
//
// The node type is parameterized using the 'like' keyword, allowing the
// routing protocol to be switched by simply changing the typename in
// omnetpp.ini — no NED file changes needed.
// =============================================================================

package vanetsimulation;

// --- INET Framework Imports ---
// Network configurator: automatically assigns IP addresses to all nodes
import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;

// Radio medium: models IEEE 802.11 wireless channel (path loss, interference)
// INET 4.4+ uses the 'wireless' subdirectory path
import inet.physicallayer.wireless.ieee80211.packetlevel.Ieee80211ScalarRadioMedium;

// INetworkNode interface: allows parameterized node type selection
import inet.node.contract.INetworkNode;

// Visualizer: provides graphical visualization in Qtenv/Tkenv
// Visualizer: provides graphical visualization in Qtenv/Tkenv
import inet.visualizer.common.IntegratedVisualizer;


// =============================================================================
// Main Network Definition
// =============================================================================
network VanetNetwork
{
    parameters:
        // Number of mobile vehicular nodes in the simulation
        int numHosts = default(25);

        // Display: background canvas slightly larger than the mobility area
        @display("bgb=1100,1100");

    submodules:
        // ---------------------------------------------------------------
        // IPv4 Network Configurator
        // Automatically assigns IP addresses and (optionally) routes.
        // In our case, static route generation is disabled because the
        // MANET routing protocol handles all routing dynamically.
        // ---------------------------------------------------------------
        configurator: Ipv4NetworkConfigurator {
            @display("p=50,50;is=s");
        }

        // ---------------------------------------------------------------
        // IEEE 802.11 Radio Medium
        // Models the wireless channel including signal propagation,
        // path loss, and interference between nodes.
        // ---------------------------------------------------------------
        radioMedium: Ieee80211ScalarRadioMedium {
            @display("p=50,100;is=s");
        }

        // ---------------------------------------------------------------
        // Integrated Visualizer (optional, for GUI mode)
        // Provides visual feedback for routes, mobility, and packets.
        // Has no effect in Cmdenv (command-line) mode.
        // ---------------------------------------------------------------
        visualizer: IntegratedVisualizer {
            @display("p=50,150;is=s");
        }

        // ---------------------------------------------------------------
        // Mobile Nodes (Vehicular Nodes)
        // The node type is parameterized — default is "AodvRouter" but
        // can be overridden in omnetpp.ini per configuration:
        //   - "AodvRouter"   → INET's built-in AODV routing
        //   - "ManetRouter"  → inetmanet's multi-protocol MANET router
        //
        // All node types that implement INetworkNode are supported.
        // ---------------------------------------------------------------
        host[numHosts]: <default("AodvRouter")> like INetworkNode {
            @display("i=misc/car;r=,,#707070;p=300,200");
        }
}
