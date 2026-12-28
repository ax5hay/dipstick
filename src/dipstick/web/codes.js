/* Common fault codes that mean the same on every car, in plain words: what it is, and where to look first.
   A code that is not here is shown without an explanation, never with a guess. */
const LIST = `
P0001|The fuel volume regulator has an electrical fault|Its plug and wiring
P0016|The crankshaft and camshaft do not agree|Oil level, then the timing chain or belt
P0030|The heater of the first oxygen sensor has an electrical fault, bank 1|The sensor's plug, fuse and wiring
P0045|The turbo control has an electrical fault|The plug on the turbo actuator
P0068|The air going in does not match the throttle|Air leaks after the filter
P0087|Fuel pressure is too low|Fuel filter first, then the pumps
P0088|Fuel pressure is too high|The pressure regulator
P0093|A large fuel leak is suspected|Look and smell for fuel before driving on
P0100|The air flow sensor has a fault|Its plug, then a dirty sensor
P0101|The air flow sensor does not fit the other readings|A dirty sensor, or an air leak after it
P0102|The air flow sensor reads too low|Its plug, or a blocked air filter
P0103|The air flow sensor reads too high|Its plug and wiring
P0106|The intake pressure sensor does not fit the other readings|Its hose and plug
P0107|The intake pressure sensor reads too low|Its plug and wiring
P0108|The intake pressure sensor reads too high|Its plug and hose
P0112|The intake air temperature sensor reads far too hot|Its plug and wiring
P0113|The intake air temperature sensor reads far too cold|Often just unplugged
P0115|The coolant temperature sensor has a fault|Its plug and wiring
P0116|The coolant temperature does not fit the other readings|Coolant level, then the sensor
P0117|The coolant temperature sensor reads far too hot|Its plug and wiring
P0118|The coolant temperature sensor reads far too cold|Often just unplugged
P0120|The throttle or pedal sensor has a fault|Its plug and wiring
P0121|The throttle or pedal sensor does not fit the other readings|A dirty throttle
P0122|The throttle or pedal sensor reads too low|Its plug and wiring
P0123|The throttle or pedal sensor reads too high|Its plug and wiring
P0125|The coolant takes too long to warm up|The thermostat
P0128|The coolant stays cooler than it should|Usually a thermostat stuck open
P0130|The first oxygen sensor has a fault, bank 1|Its plug and wiring
P0131|The first oxygen sensor reads too low, bank 1|An air leak in the exhaust or intake
P0132|The first oxygen sensor reads too high, bank 1|Its wiring, or too much fuel
P0133|The first oxygen sensor reacts slowly, bank 1|An ageing sensor, or an exhaust leak
P0134|The first oxygen sensor is silent, bank 1|Its plug and wiring
P0135|The heater of the first oxygen sensor has failed, bank 1|Its fuse, then the sensor
P0136|The second oxygen sensor has a fault, bank 1|Its plug and wiring
P0137|The second oxygen sensor reads too low, bank 1|An exhaust leak near it
P0138|The second oxygen sensor reads too high, bank 1|Its wiring
P0140|The second oxygen sensor is silent, bank 1|Its plug and wiring
P0141|The heater of the second oxygen sensor has failed, bank 1|Its fuse, then the sensor
P0171|Too much air or too little fuel, bank 1|An air leak after the filter, then the air flow sensor
P0172|Too much fuel or too little air, bank 1|The air filter, then a leaking injector
P0174|Too much air or too little fuel, bank 2|An air leak after the filter, then the air flow sensor
P0175|Too much fuel or too little air, bank 2|The air filter, then a leaking injector
P0181|The fuel temperature sensor does not fit the other readings|Its plug
P0191|The fuel pressure sensor does not fit the other readings|The fuel filter, then the sensor
P0192|The fuel pressure sensor reads too low|Its plug and wiring
P0193|The fuel pressure sensor reads too high|Its plug and wiring
P0201|Injector 1 has an electrical fault|Its plug and wiring
P0202|Injector 2 has an electrical fault|Its plug and wiring
P0203|Injector 3 has an electrical fault|Its plug and wiring
P0204|Injector 4 has an electrical fault|Its plug and wiring
P0217|The engine got too hot|Coolant level, with the engine cold, and the fan
P0221|The second throttle or pedal sensor does not fit the first|Its plug and wiring
P0230|The fuel pump supply has an electrical fault|Its fuse and relay
P0234|The turbo gives too much pressure|A sticking turbo control
P0235|The boost pressure sensor has a fault|Its plug and hose
P0236|The boost pressure sensor does not fit the other readings|Its hose, then the sensor
P0243|The turbo's pressure valve has an electrical fault|Its plug and wiring
P0299|The turbo gives too little pressure|A split or loose air hose
P0300|Several cylinders miss their combustion|Spark plugs and coils on petrol, fuel supply on diesel
P0301|Cylinder 1 misses its combustion|Its spark plug and coil, or its injector
P0302|Cylinder 2 misses its combustion|Its spark plug and coil, or its injector
P0303|Cylinder 3 misses its combustion|Its spark plug and coil, or its injector
P0304|Cylinder 4 misses its combustion|Its spark plug and coil, or its injector
P0305|Cylinder 5 misses its combustion|Its spark plug and coil, or its injector
P0306|Cylinder 6 misses its combustion|Its spark plug and coil, or its injector
P0325|The knock sensor has a fault, bank 1|Its plug and wiring
P0335|The crankshaft sensor has a fault|Its plug. The engine may stop or not start
P0336|The crankshaft sensor gives an uneven signal|Dirt or a gap at the sensor
P0340|The camshaft sensor has a fault, bank 1|Its plug and wiring
P0341|The camshaft sensor does not fit the crankshaft|The sensor, then the timing chain or belt
P0351|Ignition coil A has an electrical fault|Its plug, then the coil
P0352|Ignition coil B has an electrical fault|Its plug, then the coil
P0353|Ignition coil C has an electrical fault|Its plug, then the coil
P0354|Ignition coil D has an electrical fault|Its plug, then the coil
P0380|The glow plugs have an electrical fault|Their relay and fuse
P0400|The exhaust return flow is wrong|A dirty EGR valve
P0401|Too little exhaust is fed back in|A clogged EGR valve or cooler
P0402|Too much exhaust is fed back in|An EGR valve stuck open
P0403|The EGR valve has an electrical fault|Its plug and wiring
P0404|The EGR valve does not move as it is told|A dirty, sticking valve
P0405|The EGR position sensor reads too low|Its plug and wiring
P0406|The EGR position sensor reads too high|Its plug and wiring
P0420|The catalyst cleans less than it should, bank 1|An exhaust leak and the oxygen sensors, before the catalyst itself
P0430|The catalyst cleans less than it should, bank 2|An exhaust leak and the oxygen sensors, before the catalyst itself
P0440|The fuel tank's fume system has a fault|The fuel cap
P0441|Fuel tank fumes flow at the wrong time|The purge valve
P0442|A small leak in the fuel tank's fume system|The fuel cap's seal
P0443|The purge valve has an electrical fault|Its plug and wiring
P0446|The fume system cannot breathe|The vent valve near the tank
P0455|A large leak in the fuel tank's fume system|A loose fuel cap
P0456|A very small leak in the fuel tank's fume system|The fuel cap's seal
P0460|The fuel level sensor has a fault|Its plug at the tank
P0471|The exhaust pressure sensor does not fit the other readings|Its pipe, which clogs with soot
P0480|The radiator fan has an electrical fault|Its fuse and relay. Watch the temperature
P0500|The car's speed signal has a fault|A wheel speed sensor
P0504|The two brake pedal switches disagree|The brake light switch
P0505|The idle control has a fault|A dirty throttle
P0506|The engine idles too slowly|A dirty throttle
P0507|The engine idles too fast|An air leak after the throttle
P0520|The oil pressure sensor has a fault|Check the oil level first
P0524|The oil pressure is too low|Stop the engine and check the oil
P0544|The first exhaust temperature sensor has a fault|Its plug and wiring
P0562|The car's voltage is too low|The battery and the alternator
P0563|The car's voltage is too high|The alternator
P0571|The brake pedal switch has a fault|The brake light switch
P0601|The engine computer failed its memory check|Its supply and earth first
P0606|The engine computer found a fault in itself|Its supply and earth first
P0670|The glow plug control has an electrical fault|Its fuse and plug
P0671|The glow plug of cylinder 1 has failed|The plug itself
P0672|The glow plug of cylinder 2 has failed|The plug itself
P0673|The glow plug of cylinder 3 has failed|The plug itself
P0674|The glow plug of cylinder 4 has failed|The plug itself
P0700|The gearbox computer has stored a fault|The check-up shows what it stored
P0705|The gear lever sensor has a fault|Its adjustment and plug
P0715|The gearbox input speed sensor has a fault|Its plug and wiring
P0720|The gearbox output speed sensor has a fault|Its plug and wiring
P0730|A gear does not give the right ratio|The gearbox oil level
P0741|The torque converter does not lock|The gearbox oil
P2002|The soot filter traps less than it should, bank 1|Its pressure sensor and hoses
P2031|The second exhaust temperature sensor has a fault|Its plug and wiring
P2096|The mixture after the catalyst is too thin, bank 1|An exhaust leak
P2135|The two throttle sensors disagree|The throttle's plug
P2138|The two accelerator pedal sensors disagree|The pedal's plug
P2187|Too much air at idle, bank 1|An air leak after the filter
P2263|The turbo pressure is not what was asked for|Air hoses and the turbo control
P2452|The soot filter's pressure sensor has a fault|Its plug and hoses
P2453|The soot filter's pressure sensor does not fit the other readings|Its hoses
P2463|Too much soot has built up in the filter|A longer drive at steady speed, soon
U0001|The car's fast data line has a fault|The battery first, then the wiring
U0073|The computers cannot talk to each other|The battery first, then the wiring
U0100|The engine computer is not heard|Its fuses and supply
U0101|The gearbox computer is not heard|Its fuses and supply
U0121|The ABS computer is not heard|Its fuses and supply
U0140|The body computer is not heard|Its fuses and supply
U0151|The airbag computer is not heard|Leave it to a workshop
U0155|The instrument panel is not heard|Its fuses and supply`;
const KNOWN = new Map(LIST.trim().split("\n").map(line => { const [code, what, first] = line.split("|"); return [code, { what, first }]; }));

export const meaning = code => KNOWN.get(code) ?? null;
/* The second character says who wrote the meaning: the standard, or the car's maker. */
export const makersOwn = code => /^[PCBU]1/.test(code) || /^P3[0-3]/.test(code) || /^[CBU]2/.test(code);
