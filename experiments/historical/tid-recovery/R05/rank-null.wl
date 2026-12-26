Module[{p,x,counts,tail,crit},
 p=Expand[(1+x+x^2)^10];
 counts=CoefficientList[p,x];
 tail=Reverse[Accumulate[Reverse[counts]]];
 crit=First[Select[Range[0,20],tail[[#+1]]/3^10<=1/100&]];
 ExportString[<|"counts"->counts,"total"->Total[counts],"critical"->crit,
 "tail_at_critical"->N[tail[[crit+1]]/3^10,18],
 "pass"->(Total[counts]==3^10 && crit==17)|>,"RawJSON"]]
