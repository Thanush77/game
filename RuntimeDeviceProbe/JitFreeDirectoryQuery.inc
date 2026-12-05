// SPDX-License-Identifier: GPL-2.0-or-later
// Synchronous directory queries over an already owned directory capability.
// No process chdir, symlink traversal, callbacks, short-name invention or
// synthetic filenames. Enumeration follows Microsoft's captured-mask/cursor
// contract. Wildcard logic derives from pinned Wine match_filename_part.
#define DIRECTORY_LIMIT 4096U
#define DIRECTORY_SCAN_LIMIT 65536U
#define DIRECTORY_TOTAL_LIMIT (16*1024*1024U)
#define DIRECTORY_NO_MATCH 0xc000000fU
#define DIRECTORY_END 0x80000006U
#define DIRECTORY_OVERFLOW 0x80000005U
static void directory_clear(PCJitFreeFileSystem *fs,File *f) {
    fs->directory_bytes-=f->entry_capacity*sizeof(DirectoryEntry);
    free(f->entries);f->entries=NULL;f->entry_count=f->entry_capacity=f->entry_position=0;
    f->directory_initialized=0;f->directory_mask_chars=0;
}
static uint16_t directory_fold(uint16_t c) { return c>='a' && c<='z' ? c-32 : c; }
static int directory_wild(uint16_t c) { return c=='*' || c=='?' || c=='<' || c=='>'; }
static int directory_match(const uint16_t *name,size_t n,const uint16_t *mask,size_t m,unsigned *budget) {
    if(!*budget)return -1;
    --*budget;size_t i=0,j=0;
    while(i<n && j<m) {
        uint16_t c=mask[j];
        if(c=='*') {
            while(++j<m && mask[j]=='*') { }
            if(j==m)return 1;
            while(i<n) {
                c=mask[j]=='"' ? '.' : mask[j];
                if(!directory_wild(c))while(i<n && directory_fold(name[i])!=directory_fold(c))i++;
                int match=directory_match(name+i,n-i,mask+j,m-j,budget);
                if(match)return match;
                if(i<n)i++;else break;
            }
            break;
        }
        if(c=='<') {
            int had_dot=0;j++;
            while(i<n) {
                size_t next=i;while(next<n && name[next]!='.')next++;
                if(next==n && had_dot)break;
                if(next<n) { had_dot=1;next++; }
                if(j<m)while(i<next) {
                    c=mask[j]=='"' ? '.' : mask[j];
                    if(!directory_wild(c))while(i<next && directory_fold(name[i])!=directory_fold(c))i++;
                    int match=directory_match(name+i,n-i,mask+j,m-j,budget);
                    if(match)return match;
                    if(i<next)i++;else break;
                }
                i=next;
            }
            break;
        }
        if(c=='?') { i++;j++;continue; }
        if(c=='>') {
            j++;
            if(name[i]=='.') { while(j<m && mask[j]=='>')j++;if(j==m)i++; }
            else i++;
            continue;
        }
        if(directory_fold(c=='"' ? '.' : c)!=directory_fold(name[i]))return 0;
        i++;j++;
    }
    while(j<m && (mask[j]=='*' || mask[j]=='<' || mask[j]=='"' || mask[j]=='>'))j++;
    return i==n && j==m;
}
static int directory_utf16(const char *name,uint16_t out[256],uint16_t *chars) {
    const unsigned char *p=(const unsigned char *)name;size_t count=0;
    while(*p) {
        unsigned char first=*p++;uint32_t value=first;unsigned extra=0;
        if(first>=0xc2 && first<=0xdf) { value=first&31;extra=1; }
        else if(first>=0xe0 && first<=0xef) { value=first&15;extra=2; }
        else if(first>=0xf0 && first<=0xf4) { value=first&7;extra=3; }
        else if(first>=0x80)return 0;
        for(unsigned i=0;i<extra;i++) { if((*p&0xc0)!=0x80)return 0;value=(value<<6)|(*p++&63); }
        if((extra==1 && value<0x80) || (extra==2 && value<0x800) || (extra==3 && value<0x10000) ||
           value>0x10ffff || (value>=0xd800 && value<=0xdfff))return 0;
        if(count+(value>0xffff ? 2 : 1)>256)return 0;
        if(value>0xffff) { value-=0x10000;out[count++]=(uint16_t)(0xd800+(value>>10));out[count++]=(uint16_t)(0xdc00+(value&1023)); }
        else out[count++]=(uint16_t)value;
    }
    *chars=(uint16_t)count;return 1;
}
static int directory_compare(const void *first,const void *second) {
    const DirectoryEntry *a=first,*b=second;size_t n=a->chars<b->chars ? a->chars : b->chars;
    for(size_t i=0;i<n;i++)if(a->name[i]!=b->name[i])return a->name[i]<b->name[i] ? -1 : 1;
    return (a->chars>b->chars)-(a->chars<b->chars);
}
static int directory_snapshot(Call *c,File *f,uint64_t mask) {
    // Failed first attempts must not capture a half-validated search mask.
    directory_clear(c->fs,f);
    if(mask) {
        uint8_t us[16];if(!get(c,mask,us,sizeof(us)))return 0;
        uint16_t length=0,maximum=0;uint64_t buffer=0;
        memcpy(&length,us,2);memcpy(&maximum,us+2,2);memcpy(&buffer,us+8,8);
        if((length&1) || maximum<length || length>sizeof(f->directory_mask)) { *c->status=INVALID_PARAMETER;return 0; }
        if(length && !get(c,buffer,f->directory_mask,length))return 0;
        f->directory_mask_chars=length/2;
        for(size_t i=0;i<f->directory_mask_chars;i++) {
            uint16_t ch=f->directory_mask[i];
            // Unicode names are returned intact. Non-ASCII literal case
            // folding waits for an original Windows NLS provider.
            if(!ch || ch=='/' || ch=='\\' || ch==':') { *c->status=NAME_INVALID;return 0; }
            if(ch>127) { *c->status=NOT_SUPPORTED;return 0; }
        }
    }
    // openat creates a separate enumeration offset; dup would share offsets
    // with other handles to a drive root and silently empty later snapshots.
    int fd=openat(f->fd,".",O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
    if(fd<0) { *c->status=host_status(errno);return 0; }
    DIR *dir=fdopendir(fd);if(!dir) { int saved=errno;close(fd);*c->status=host_status(saved);return 0; }
    int failed=0;unsigned scanned=0;struct dirent *item;
    for(;;) {
        errno=0;item=readdir(dir);
        if(!item) { if(errno) { *c->status=host_status(errno);failed=1; }break; }
        if(++scanned>DIRECTORY_SCAN_LIMIT) { *c->status=NOT_SUPPORTED;failed=1;break; }
        if(!strcmp(item->d_name,".") || !strcmp(item->d_name,".."))continue;
        DirectoryEntry entry={0};
        if(!directory_utf16(item->d_name,entry.name,&entry.chars))continue;
        unsigned budget=65536;int match=f->directory_mask_chars ?
            directory_match(entry.name,entry.chars,f->directory_mask,f->directory_mask_chars,&budget) : 1;
        if(match<0) { *c->status=NOT_SUPPORTED;failed=1;break; }
        if(!match)continue;
        if(fstatat(fd,item->d_name,&entry.stat,AT_SYMLINK_NOFOLLOW)) {
            if(errno==ENOENT)continue;
            *c->status=host_status(errno);failed=1;break;
        }
        // Paths which cannot be opened by this confined backend cannot
        // enumerate host symlink targets or fabricated directory contents.
        if(S_ISLNK(entry.stat.st_mode))continue;
        if(f->entry_count==f->entry_capacity) {
            size_t capacity=f->entry_capacity ? f->entry_capacity*2 : 32;
            size_t additional=(capacity-f->entry_capacity)*sizeof(DirectoryEntry);
            if(capacity>DIRECTORY_LIMIT || additional>DIRECTORY_TOTAL_LIMIT-c->fs->directory_bytes) {
                *c->status=NO_MEMORY;failed=1;break;
            }
            DirectoryEntry *entries=realloc(f->entries,capacity*sizeof(*entries));
            if(!entries) { *c->status=NO_MEMORY;failed=1;break; }
            c->fs->directory_bytes+=additional;f->entries=entries;f->entry_capacity=capacity;
        }
        f->entries[f->entry_count++]=entry;
    }
    closedir(dir);
    if(failed) { directory_clear(c->fs,f);return 0; }
    if(f->entry_count>1)qsort(f->entries,f->entry_count,sizeof(*f->entries),directory_compare);
    f->directory_initialized=1;return 1;
}
static void directory_record(uint8_t *record,const DirectoryEntry *entry,uint32_t kind,uint32_t index,size_t fixed) {
    memcpy(record+4,&index,4);uint32_t name_bytes=entry->chars*2U;
    if(kind==12) { memcpy(record+8,&name_bytes,4);return; }
    uint8_t basic[40];stat_basic_information(&entry->stat,basic);memcpy(record+8,basic,32);
    uint64_t size=S_ISDIR(entry->stat.st_mode)?0:(uint64_t)entry->stat.st_size;
    uint64_t allocation=(uint64_t)entry->stat.st_blocks*512;
    memcpy(record+40,&size,8);memcpy(record+48,&allocation,8);memcpy(record+56,basic+32,4);
    memcpy(record+60,&name_bytes,4);
    (void)fixed; // EA and short-name fields remain genuinely unsupported/zero.
}
static void query_directory(Call *c,const uint64_t *a) {
    uint64_t io=a[4];if(!memory(c,io,16,UC_PROT_WRITE))return;
    File *f=file(c,a[0]);if(!f) { io_result(c,io,*c->status,0);return; }
    uint32_t length=(uint32_t)a[6],kind=(uint32_t)a[7];
    size_t fixed=kind==1 ? 64 : kind==2 ? 68 : kind==3 ? 94 : kind==12 ? 12 : 0;
    if(!f->directory) { io_result(c,io,INVALID_PARAMETER,0);return; }
    if(!(f->access&1U) && !(f->access&0x80000000U)) { io_result(c,io,ACCESS_DENIED,0);return; }
    if(a[1] || a[2] || a[3]) { io_result(c,io,NOT_SUPPORTED,0);return; }
    if(!fixed) { io_result(c,io,0xc0000003U,0);return; }
    if(length<fixed) { io_result(c,io,0xc0000004U,0);return; }
    if(length>READ_LIMIT) { io_result(c,io,NOT_SUPPORTED,0);return; }
    if(!memory(c,a[5],length,UC_PROT_WRITE)) { io_result(c,io,*c->status,0);return; }
    if(overlap(a[5],length,io,16)) { io_result(c,io,INVALID_PARAMETER,0);return; }
    int first=!f->directory_initialized;
    if(first && !directory_snapshot(c,f,a[9])) { io_result(c,io,*c->status,0);return; }
    size_t position=(uint8_t)a[10] ? 0 : f->entry_position;
    if(position==f->entry_count) { io_result(c,io,first ? DIRECTORY_NO_MATCH : DIRECTORY_END,0);return; }
    uint8_t *data=calloc(1,length);if(!data) { io_result(c,io,NO_MEMORY,0);return; }
    size_t used=0,previous=SIZE_MAX;uint32_t status=SUCCESS;
    while(position<f->entry_count) {
        const DirectoryEntry *entry=&f->entries[position];size_t start=(used+7)&~(size_t)7;
        size_t record=fixed+entry->chars*2;
        if(start>length || record>length-start) {
            if(!used && first) {
                directory_record(data,entry,kind,(uint32_t)position+1,fixed);
                size_t partial=(length-fixed)&~(size_t)1;
                memcpy(data+fixed,entry->name,partial);used=fixed+partial;position++;status=DIRECTORY_OVERFLOW;
            }
            break;
        }
        directory_record(data+start,entry,kind,(uint32_t)position+1,fixed);
        memcpy(data+start+fixed,entry->name,entry->chars*2);
        if(previous!=SIZE_MAX) { uint32_t next=(uint32_t)(start-previous);memcpy(data+previous,&next,4); }
        previous=start;used=start+record;position++;
        if((uint8_t)a[8])break;
    }
    if(used && !put(c,a[5],data,used)) { free(data);return; }
    free(data);io_result(c,io,status,used);
    if(*c->error==UC_ERR_OK)f->entry_position=position;
#ifdef PC_JF_FILE_TRACE
    fprintf(stderr,"[directory-query-result] class=%u bytes=%zu entries=%zu cursor=%zu status=%x\n",
        kind,used,f->entry_count,f->entry_position,*c->status);
#endif
}
