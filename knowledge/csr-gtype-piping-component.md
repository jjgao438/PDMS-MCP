# CSRM: Piping Component (COMP; SCOM) — GTYPE

来源：CSRM.chm（Reference Manual Catalogues and Specifications 12 Series, Catalogue Database Structure），文件 GTYPE.pdf。

要点：管件元件属性 = PTREF（点集）/ GMREF（几何集）/ PARAM（参数值表）/ **GTYPE（通用类型字，必须取下表之一，否则分支数据一致性检查不工作）** / DTREF（数据集引用）。


## Page 1

Piping Component (COMP; SCOM)
The attributes of a Piping Component are:
Reference Manual Catalogues and Specifications 12 Series
Chapter: Catalogue Database Structure
• PTREF - reference to a 3D Pointset element.
• GMREF - reference to a 3D Geomset element.
• PARAM - the component parameters,  a list of values used in the 3D Pointset and 3D Geomset to 
define the Component.
• GTYPE - a word attribute indicating the  generic type of the Piping Component, selected from the
following:
ATTA - attachment 
BEND - pipe bend 
CAP - end cap 
CLOS - closure 
COUP - coupling 
CROS - cross piece 
DUCT - ducting 
ELBO - fitting elbow 
FBLI - blind flange 
FILT - filter 
FLAN or FLG - flange 
FTUB - fixed length tube 
GASK - gasket
HELE - hanger element
INST - instrument 
INSU - insulation 
LJSE - lap joint stub end
NOZZ - nozzle 
OLET - weldolets 
PCOM - pipe component 
REDU - reducer 
SHU - standard hook-up 
TEE - fitting tee 
TRAC - tracing 
TRAP - steam trap 
TUBE - implied tube
UNIO - union 
VALV - valve 
Page 1 of 2Piping Component (COMP; SCOM)
2019/2/25mk:@MSITStore:D:\AVEVA\Plant\PDMS12.1.SP5\Documentation\CSRM.chm::/CS...

## Page 2

The GTYPE must be set as one of the above, otherwise a data consistency check on a Branch containing 
the Component will not work correctly.
VENT - open-ended pipe or vent
VFWA - four-way valve 
VTWA - three-way valve 
WELD - weld
• DTREF - reference to a Dataset element. 
Copyright 1974 to current year. AVEVA Solutions Limited and its subsidiaries. All rights reserved.
Page 2 of 2Piping Component (COMP; SCOM)
2019/2/25mk:@MSITStore:D:\AVEVA\Plant\PDMS12.1.SP5\Documentation\CSRM.chm::/CS...
