LITPROG  START   1000
FIRST    LDA     =C'HELLO'
         STA     BUFFER
         LDX     =X'05'
         LTORG
         CLEAR   A
         CLEAR   X
         LDS     =C'SICXE'
         LDT     =X'FF'
         RSUB
BUFFER   RESB    16
WORK     RESW    4
         END     FIRST
