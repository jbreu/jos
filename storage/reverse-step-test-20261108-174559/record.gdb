set pagination off
set confirm off
set disassembly-flavor intel
file C:/Users/Jakob/Documents/workspace/jos/dist/x86_64/kernel.bin
target remote 127.0.0.1:56900
hbreak *0xffff8000010bc9ae
continue
printf "RECORD_BREAK_PC=%#llx\n", $pc
x/i $pc
monitor info replay
stepi 8
printf "RECORD_END_PC=%#llx\n", $pc
monitor info replay
monitor quit
