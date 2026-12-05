// SPDX-License-Identifier: GPL-2.0-or-later
// Lower the existing decoder's validated register-only forms. Memory, stack,
// native calls and unsupported forms keep the original permission/fault path.
static JSnowIROperation jsnow_lower_ir(const AdapterBlockOperation *op) {
    JSnowIROperation ir={0};
    unsigned form=op->integer_form;
    if(!form || op->memory_bytes)return ir;
    bool alu=form>=FORM_ALU64 && form<FORM_ALU32+9;
    bool move=form==FORM_MOV64 || form==FORM_MOV32 || form==FORM_MOV_BYTE;
    bool extend=form==FORM_MOVZX_BYTE || form==FORM_MOVSX_BYTE64 ||
        form==FORM_MOVSX_BYTE32 || form==FORM_MOVZX_WORD || form==FORM_MOVSXD;
    bool shift=form>=FORM_SHL32 && form<=FORM_SAR64;
    bool incdec=form>=FORM_INC64 && form<=FORM_DEC32;
    bool branch=form==FORM_JMP || (form>=FORM_JCC && form<FORM_JCC+16);
    if(!(alu || move || extend || shift || incdec || branch))return ir;
    ir.form=(uint8_t)form;ir.length=op->length;
    ir.value=branch ? op->jump_target : op->immediate;
    ir.flags=op->src_imm ? JSNOW_IR_IMMEDIATE : 0;
    ir.destination=op->to_reg ? op->reg_offset : op->rm_offset;
    ir.source=op->to_reg ? op->rm_offset : op->reg_offset;
    if(extend) { ir.destination=op->reg_offset;ir.source=op->rm_offset; }
    if(shift || incdec)ir.destination=op->rm_offset;
    // Only validated offsets from the decoder reach the native handler.
    if(ir.destination>sizeof(struct Machine)-8 || ir.source>sizeof(struct Machine)-8)
        return (JSnowIROperation){0};
    return ir;
}
