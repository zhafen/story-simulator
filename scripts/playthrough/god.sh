# god.sh NAME [< answer]: for an agent playing NAME (GODS=session). Hands in the answer, if any, then waits for the next choice asked of them.
A=${SP:?}/ask; mkdir -p $A; cd $A
[ -t 0 ] || { cat > $1.tmp; [ -s $1.tmp ] && mv $1.tmp $1.answer; }
for i in $(seq 1150); do [ -f $1.prompt ] && { mv $1.prompt $1.asked; cat $1.asked; exit; }; sleep .5; done; echo IDLE
