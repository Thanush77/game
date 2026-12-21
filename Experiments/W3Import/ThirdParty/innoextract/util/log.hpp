// Altered for HALLOW's W3Import (not the original innoextract file): a small logger with the same interface.
// Warnings are counted (setup::info retries other format versions when a parse warns) and kept for the caller.
#ifndef INNOEXTRACT_UTIL_LOG_HPP
#define INNOEXTRACT_UTIL_LOG_HPP
#include <sstream>
#include <string>
#include <vector>
#include <cstddef>

#define debug(...)
#define log_info if (true) {} else ::logger(::logger::Info)
#define log_warning ::logger(::logger::Warning)
#define log_error   ::logger(::logger::Error)

class logger {
public:
	enum log_level { Debug, Info, Warning, Error };
	static size_t total_warnings, total_errors;
	static std::vector<std::string> messages;      // the most recent warnings and errors, newest last
	static int suppressed;                         // > 0 while a warning_suppressor is active
	explicit logger(log_level l) : level(l) { }
	logger(const logger &) = delete; logger & operator=(const logger &) = delete;
	template <class T> logger & operator<<(const T & v) { buffer << v; return *this; }
	~logger();
private:
	log_level level; std::ostringstream buffer;
};

class warning_suppressor {
	size_t warnings, errors; bool active;
public:
	warning_suppressor() : warnings(logger::total_warnings), errors(logger::total_errors), active(true) { logger::suppressed++; }
	~warning_suppressor() { restore(); }
	void restore() { if (!active) return; active = false; logger::suppressed--; size_t w = logger::total_warnings - warnings, e = logger::total_errors - errors; logger::total_warnings = warnings; logger::total_errors = errors; warnings = w; errors = e; }
	void flush() { restore(); logger::total_warnings += warnings; logger::total_errors += errors; }
	operator bool() const { return active ? (logger::total_warnings > warnings || logger::total_errors > errors) : (warnings || errors); }
};
#endif
