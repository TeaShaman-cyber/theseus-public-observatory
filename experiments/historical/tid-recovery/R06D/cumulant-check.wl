Module[{q,a,m,c2,c3,c4,c5,c6,h,tau,alpha,contrast},
 h[q_]:=m+c2*q/2+c3*q^2/6+c4*q^3/24+c5*q^4/120+c6*q^5/720;
 tau=q*h[q]-1;alpha=D[tau,q];
 contrast=Expand[h[-a]-h[a]];
 ExportString[<|"contrast"->ToString[contrast,InputForm],
 "half"->ToString[contrast/.a->1/2,InputForm],
 "gaussianWidth"->ToString[Expand[(alpha/.q->5)-(alpha/.q->-5)]/.{c3->0,c4->0,c5->0,c6->0},InputForm],
 "pass"->(FullSimplify[contrast== -a*c2-a^3*c4/12-a^5*c6/360])|>,"RawJSON"]]
