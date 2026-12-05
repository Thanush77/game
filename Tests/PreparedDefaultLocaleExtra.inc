/* The reached request uses the process user locale and a positive count that
 * includes embedded NULs. This reference is deliberately explicit: ASCII and
 * Latin capital ranges, plus the four Windows1252 capitals outside those ranges.
 * It is not produced by the casing implementation under test. */
    #include "DefaultLocaleReference.h"
    unsigned profile_cases=0,profile_rejections=0;
    uint16_t profile_input[256],profile_lower[256];
    for(unsigned i=0;i<256;i++) {
        uint16_t value=profile_reference_windows1252[i];profile_input[i]=value;
        if((value>='A'&&value<='Z')||(value>=0xc0&&value<=0xd6)||(value>=0xd8&&value<=0xde))value+=32;
        else if(value==0x152)value=0x153;
        else if(value==0x160)value=0x161;
        else if(value==0x178)value=0xff;
        else if(value==0x17d)value=0x17e;
        profile_lower[i]=value;
    }
    for(unsigned mode=0;mode<2;mode++)for(unsigned query=0;query<2;query++) {
        case_name="explicit-user-default-256-Windows1252-words";
        JNPreparedWin32 *state;JNPreparedSession *s=make(&state,mode,"en-US","en-US");
        put(s,MAP_LOCALE,0);put(s,MAP_FLAGS,0x100);put(s,MAP_SOURCE_COUNT,256);
        memcpy(checked(s,MAP_INPUT,sizeof(profile_input),1),profile_input,sizeof(profile_input));
        put(s,MAP_DESTINATION,query?0:MAP_OUTPUT);put(s,MAP_DESTINATION_COUNT,query?0:256);
        verify(s,256,MAP_CHECK_ERROR,MAP_OUTPUT,query?NULL:profile_lower,query?0:256,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
        assert(state->nls.configured&&!jn_prepared_win32_configure_locales(state,"tr-TR","en-US"));
        dispose(s,state);profile_cases++;
    }
    for(unsigned mode=0;mode<2;mode++) {
        case_name="unconfigured-default-still-rejects";
        JNPreparedWin32 *state;JNPreparedSession *s=make(&state,mode,NULL,NULL);
        put(s,MAP_LOCALE,0);put(s,MAP_FLAGS,0x100);put(s,MAP_SOURCE_COUNT,256);
        put(s,MAP_DESTINATION,0);put(s,MAP_DESTINATION_COUNT,0);
        memcpy(checked(s,MAP_INPUT,sizeof(profile_input),1),profile_input,sizeof(profile_input));
        stopped(s,JN_PREPARED_UNSUPPORTED,MAP_CHECK_BYTES,MAP_CHECK_BYTES);
        assert(s->result.stop_target==0&&!state->nls.configured);dispose(s,state);profile_rejections++;
    }
    {
        JNPreparedWin32 *state=jn_prepared_win32_create();assert(state);
        assert(jn_prepared_win32_configure_locales(state,"en-US","en-US"));
        unsigned char saved[sizeof(state->nls)];memcpy(saved,&state->nls,sizeof(saved));
        int canonical=state->user_locale_name_canonical;
        assert(!jn_prepared_win32_configure_locales(state,"tr-TR","not-a-profile"));
        assert(!memcmp(saved,&state->nls,sizeof(saved))&&state->user_locale_name_canonical==canonical);
        assert(!jn_prepared_win32_configure_locales(state,"not-a-profile","tr-TR"));
        assert(!memcmp(saved,&state->nls,sizeof(saved))&&state->user_locale_name_canonical==canonical);
        jn_prepared_win32_destroy(state);profile_rejections+=2;
    }
    printf("{\"profileSdkCases\":%u,\"profileRejectedCases\":%u,\"all256WordsChecked\":true,\"ownerProfileIsExplicit\":true,\"guestLocaleUnchangedAfterBind\":true}\n",profile_cases,profile_rejections);
