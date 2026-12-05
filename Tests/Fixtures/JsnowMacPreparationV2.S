/* Owned deterministic fixture. It is compiled to a real Windows PE and passed
 * through the unchanged PreparePE compiler. Repeated local calls ensure that
 * the generated root reaches an already-admitted owner through a local goto.
 * It is not GTA code or a performance workload. */
.intel_syntax noprefix
.text
.globl MacPreparationMain
MacPreparationMain:
    sub rsp, 40
    mov ecx, 0x12345678
    call [rip + __imp_SetLastError]
    call MacPreparationLoad
    call MacPreparationLoad
    add rsp, 40
    ret
.org 0x80
MacPreparationLoad:
    mov rax, [rip + MacPreparationData]
    call MacPreparationIncrement
    mov [rip + MacPreparationData], rax
    ret
.org 0xc0
MacPreparationIncrement:
    lea rax, [rax + 1]
    mov rbx, rax
    ret
.data
.balign 16
MacPreparationData:
    .quad 40
    .space 512
