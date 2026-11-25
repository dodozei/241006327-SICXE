COPY     START   1000
FIRST    STL     RETADR
CLOOP    +JSUB   RDREC
         LDA     #3
         COMPR   A,S
         CLEAR   X
         BASE    LENGTH
         STCH    BUFFER,X
         NOBASE
LOOP     JLT     LOOP
         J       @RETADR
         +LDA    =C'EOF'
         RSUB
EOF      BYTE    C'EOF'
RETADR   RESW    1
LENGTH   RESW    1
BUFFER   RESB    10
RDREC    CLEAR   X
         RSUB
         END     FIRST
