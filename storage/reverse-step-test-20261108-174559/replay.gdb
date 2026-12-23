set pagination off
set confirm off
set disassembly-flavor intel
file C:/Users/Jakob/Documents/workspace/jos/dist/x86_64/kernel.bin
target remote 127.0.0.1:56904
hbreak *0xffff8000010bc9ae
continue
printf "REPLAY_BREAK_PC=%#llx\n", $pc
x/i $pc
monitor info replay
rsi
printf "REVERSE_PC=%#llx\n", $pc
x/i $pc
monitor info replay
stepi
printf "FORWARD_PC=%#llx\n", $pc
monitor info replay
