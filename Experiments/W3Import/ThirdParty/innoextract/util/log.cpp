// Altered for HALLOW's W3Import: see log.hpp.
#include "util/log.hpp"
size_t logger::total_warnings = 0, logger::total_errors = 0;
std::vector<std::string> logger::messages;
int logger::suppressed = 0;
logger::~logger() {
	if (level == Warning) total_warnings++; else if (level == Error) total_errors++; else return;
	if (suppressed == 0) { messages.push_back((level == Warning ? "warning: " : "error: ") + buffer.str()); if (messages.size() > 200) messages.erase(messages.begin()); }
}
