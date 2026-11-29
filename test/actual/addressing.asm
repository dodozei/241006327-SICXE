ADDRPROG START   0
FIRST    STL     RETADR
         LDA     #100
         LDS     #DATA
         LDT     @DATA
         BASE    BUFFER
         CLEAR   X
         STCH    BUFFER,X
         +JSUB   FARPROC
         NOBASE
RETADR   RESW    1
DATA     WORD    200
BUFFER   RESB    4096
FARPROC  CLEAR   A
         RSUB
         END     FIRST
