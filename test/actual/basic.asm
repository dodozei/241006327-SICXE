BASIC    START   1000
FIRST    LDA     ALPHA
         ADD     BETA
         STA     GAMMA
         LDCH    CHARZ
         STCH    C1
         CLEAR   A
         CLEAR   X
         ADDR    A,X
         RSUB
ALPHA    WORD    10
BETA     WORD    20
GAMMA    RESW    1
CHARZ    BYTE    C'Z'
C1       BYTE    X'F1'
         END     FIRST
