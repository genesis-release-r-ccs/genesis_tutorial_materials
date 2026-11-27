NSOD=`grep "SOD SOD" conf0.pdb | wc -l`
NCLA=`grep "CLA CLA" conf0.pdb | wc -l`
NWat=`grep "TIP3" conf0.pdb | wc -l`
## check the number of molecules
echo $NSOD $NCLA $NWat

topdir=../../spica_v2.0/topology

python3 ../../spica-tools/bin/cg_spica setup_gns  \
    protein.CG_A.top 1 \
    $topdir/SOD.top $NSOD \
    $topdir/CLA.top $NCLA  \
    $topdir/WAT.top $NWat \
    ../../spica_v2.0/spica_protein_v2.prm conf0.pdb
