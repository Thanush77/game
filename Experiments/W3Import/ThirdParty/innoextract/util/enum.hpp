/*
 * Copyright (C) 2011-2014 Daniel Scharrer
 *
 * This software is provided 'as-is', without any express or implied
 * warranty.  In no event will the author(s) be held liable for any damages
 * arising from the use of this software.
 *
 * Permission is granted to anyone to use this software for any purpose,
 * including commercial applications, and to alter it and redistribute it
 * freely, subject to the following restrictions:
 *
 * 1. The origin of this software must not be misrepresented; you must not
 *    claim that you wrote the original software. If you use this software
 *    in a product, an acknowledgment in the product documentation would be
 *    appreciated but is not required.
 * 2. Altered source versions must be plainly marked as such, and must not be
 *    misrepresented as being the original software.
 * 3. This notice may not be removed or altered from any source distribution.
 */

/*!
 * \file
 *
 * Utilities to associate strings with enum values.
 */
// Altered for HALLOW's W3Import: the printing operators are removed (nothing is printed on the phone).
#ifndef INNOEXTRACT_UTIL_ENUM_HPP
#define INNOEXTRACT_UTIL_ENUM_HPP

#include <stddef.h>
#include <ostream>

#include <boost/range/size.hpp>
#include <boost/utility/enable_if.hpp>

#include "util/flags.hpp"

template <class Enum>
struct get_enum {
	typedef Enum type;
};
template <class Enum>
struct get_enum< flags<Enum> > {
	typedef Enum type;
};

template <class Enum>
struct enum_names {
	
	const size_t count;
	
	const char * name;
	
	const char * names[1];
	
};

#define NAMED_ENUM(Enum) \
	template <> struct enum_names<get_enum<Enum>::type> { \
		enum { named = 1 }; \
		static const char * name; \
		static const char * names[]; \
		static const size_t count; \
	};
	
#define NAMED_FLAGS(Flags) \
	FLAGS_OVERLOADS(Flags) \
	NAMED_ENUM(Flags)

#define NAMES(Enum, Name, ...) \
	const char * enum_names<get_enum<Enum>::type>::name = (Name); \
	const char * enum_names<get_enum<Enum>::type>::names[] = { __VA_ARGS__ }; \
	const size_t enum_names<get_enum<Enum>::type>::count \
	 = size_t(boost::size(enum_names<get_enum<Enum>::type>::names));

#define USE_ENUM_NAMES(Enum) \
	(void)enum_names<get_enum<Enum>::type>::count; \
	(void)enum_names<get_enum<Enum>::type>::name; \
	(void)enum_names<get_enum<Enum>::type>::names;

#define USE_FLAG_NAMES(Flags) \
	USE_FLAGS_OVERLOADS(Flags) \
	USE_ENUM_NAMES(Flags)

#endif // INNOEXTRACT_UTIL_ENUM_HPP
