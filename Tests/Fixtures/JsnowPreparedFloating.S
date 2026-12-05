.intel_syntax noprefix
.text
.globl HelloMain
HelloMain:
    sub rsp,40
    mov ecx,77
    lock dec dword ptr [rip+counter]
    jnz failed
    stc
    lock inc dword ptr [rip+counter]
    jnc failed
    cmp dword ptr [rip+counter],1
    jne failed
    mov rax,0x1122334455667788
    mov rdx,0x99aabbccddeeff00
    shld rax,rdx,40
    mov rdx,0x66778899aabbccdd
    cmp rax,rdx
    jne failed
    mov eax,1
    test al,1
    jz failed
    test eax,2
    jnz failed
    mov eax,255
    shr al,3
    cmp al,31
    jne failed
    mov ax,0x8000
    sar ax,1
    cmp ax,0xc000
    jne failed
    mov edx,1
    ror edx,1
    jnc failed
    cmp edx,0x80000000
    jne failed
    mov eax,8
    bt eax,3
    jnc failed
    xor eax,eax
    tzcnt eax,eax
    jnc failed
    cmp eax,32
    jne failed
    mov eax,1
    tzcnt eax,eax
    jnz failed
    mov rax,0x8000000000000000
    mov r8,3
    mul r8
    jnc failed
    cmp rdx,1
    jne failed
    mov r10,0x8000000000000000
    cmp rax,r10
    jne failed
    mov rax,-4
    imul r8
    jo failed
    cmp rax,-12
    jne failed
    cmp rdx,-1
    jne failed
    movups xmm0,xmmword ptr [rip+seed]
    mov eax,-4
    cvtsi2ss xmm0,eax
    cvttss2si eax,xmm0
    cmp eax,-4
    jne failed
    mov rax,16777217
    cvtsi2ss xmm0,rax
    movd eax,xmm0
    cmp eax,0x4b800000
    jne failed
    mov eax,3
    cvtsi2ss xmm0,eax
    addss xmm0,dword ptr [rip+single]
    mulss xmm0,dword ptr [rip+single]
    subss xmm0,dword ptr [rip+single]
    divss xmm0,dword ptr [rip+single]
    cvttss2si rax,xmm0
    cmp rax,4
    jne failed
    cvtss2sd xmm0,xmm0
    addsd xmm0,qword ptr [rip+double]
    cvttsd2si eax,xmm0
    cmp eax,7
    jne failed
    cvtsd2ss xmm0,xmm0
    maxss xmm0,dword ptr [rip+single]
    minss xmm0,dword ptr [rip+single]
    ucomiss xmm0,dword ptr [rip+single]
    jne failed
    mov rax,-9
    cvtsi2sd xmm1,rax
    cvttsd2si rax,xmm1
    cmp rax,-9
    jne failed
    cvtsi2sd xmm1,dword ptr [rip+integer]
    ucomisd xmm1,qword ptr [rip+double]
    jae failed
    movups xmm0,xmmword ptr [rip+packed_a]
    movups xmm1,xmmword ptr [rip+packed_b]
    addps xmm0,xmm1
    movq rax,xmm0
    mov rdx,0x4100000040c00000
    cmp rax,rdx
    jne failed
    movlps qword ptr [rip+scratch],xmm0
    cmp qword ptr [rip+scratch],rax
    jne failed
    movups xmm0,xmmword ptr [rip+bytes_data]
    pxor xmm1,xmm1
    punpcklbw xmm0,xmm1
    movq rax,xmm0
    mov rdx,0x0004000300020001
    cmp rax,rdx
    jne failed
    movups xmm1,xmmword ptr [rip+words_data]
    pshuflw xmm0,xmm1,0x1b
    movq rax,xmm0
    mov rdx,0x0001000200030004
    cmp rax,rdx
    jne failed
    movups xmm0,xmmword ptr [rip+qwords_a]
    paddq xmm0,xmmword ptr [rip+qwords_b]
    movq rax,xmm0
    cmp rax,3
    jne failed
    movhps qword ptr [rip+scratch],xmm0
    cmp qword ptr [rip+scratch],0
    jne failed
    movups xmm1,xmmword ptr [rip+packed_b]
    movups xmm0,xmmword ptr [rip+packed_a]
    shufps xmm0,xmm1,0x1b
    movq rax,xmm0
    mov rdx,0x4040000040800000
    cmp rax,rdx
    jne failed
    pshufd xmm0,xmm1,0x4e
    movq rax,xmm0
    mov rdx,0x4100000040e00000
    cmp rax,rdx
    jne failed
    movq xmm0,qword ptr [rip+packed_a]
    movq rax,xmm0
    mov rdx,0x400000003f800000
    cmp rax,rdx
    jne failed
    movups xmm0,xmmword ptr [rip+negative]
    andps xmm0,xmmword ptr [rip+absolute_mask]
    ucomiss xmm0,dword ptr [rip+single]
    jne failed
    cmpss xmm0,xmm0,6
    movd eax,xmm0
    test eax,eax
    jnz failed
    xor ecx,ecx
failed:
    call ExitProcess
    add rsp,40
    ret
.section .rdata,"dr"
.p2align 4
seed: .long 0,0x11223344,0x55667788,0x12345678
single: .float 2.5
double: .double 2.5
integer: .long -12
.p2align 4
packed_a: .float 1,2,3,4
packed_b: .float 5,6,7,8
negative: .float -2.5,-3,-4,-5
absolute_mask: .long 0x7fffffff,0x7fffffff,0x7fffffff,0x7fffffff
bytes_data: .byte 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
words_data: .short 1,2,3,4,5,6,7,8
qwords_a: .quad 1,-1
qwords_b: .quad 2,1
.data
.p2align 3
scratch: .quad 0
counter: .long 1
