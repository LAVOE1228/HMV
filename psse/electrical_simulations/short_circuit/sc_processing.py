import time
import os
import pandas as pd


def encode_complex_number_xbyr(cnum):
    r = cnum.real
    x = cnum.imag
    csign = "+j"
    if x < 0:
        csign = "-j"
        x = abs(x)

    if r == 0:
        rstr = ""
        xbyr = ""
    else:
        rstr = "%9.6f" % r
        xbyr = "%9.6f" % (x / r)

    if x == 0:
        xstr = ""
        csign = ""
    else:
        xstr = "%9.6f" % x

    cstr = "%(rstr)s%(csign)s%(xstr)s, %(xbyr)s" % vars()

    return cstr


def current_magnitude(fmt, cmplxvalue):
    if fmt == "rectangular":
        return abs(cmplxvalue)
    else:
        return cmplxvalue.real


def create_report(psse, rlst, rptfile, flt3ph, fltlg):

    if rlst.ierr != 0:
        # raise "pssarraysERROR", ("pssarrays.ascc_currents error= %d\n" % rlst.ierr)
        raise Exception("pssarraysERROR", ("pssarrays.ascc_currents error= %d\n" % rlst.ierr))
    # rptfile=None

    if rptfile:
        fpath, fext = os.path.splitext(rptfile)
        if not fext:
            rptfile = fpath + ".txt"
        rptfile_h = open(rptfile, "w")
        report = rptfile_h.write
    else:
        psse.psspy.beginreport()
        report = psse.psspy.report

    nfbus = len(rlst.fltbus)
    ttlstr = "PSS(R)E ASCC SHORT CIRCUIT CURRENTS" + 10 * " " + time.ctime()
    ln1str, ln2str = psse.psspy.titldt()
    maxlen = max(len(ttlstr), len(ln1str), len(ln2str))
    report(ttlstr.center(maxlen))
    report("\n")
    report(ln1str.center(maxlen))
    report("\n")
    report(ln2str.center(maxlen))
    report("\n\n")

    scunit = rlst.scunit
    scfmt = rlst.scfmt
    if scunit == "pu":
        units = "PU"
    else:
        units = "AMP"
    unitstr = units.center(10)
    clnhdr = "   BUS     " + 6 * unitstr + "\n"

    df_rows = []

    for i in range(nfbus):
        fbus = rlst.fltbus[i]
        # ----- 3 PHASE FAULT -----
        if flt3ph:
            df_rows.append(
                {
                    "bus": fbus,
                    "type": "3PH",
                    "ia1": current_magnitude(scfmt, rlst.flt3ph[i].ia1),
                    "ia2": current_magnitude(scfmt, rlst.flt3ph[i].ia2),
                    "ia0": current_magnitude(scfmt, rlst.flt3ph[i].ia0),
                    "ia": current_magnitude(scfmt, rlst.flt3ph[i].ia),
                    "ib": current_magnitude(scfmt, rlst.flt3ph[i].ib),
                    "ic": current_magnitude(scfmt, rlst.flt3ph[i].ic),
                }
            )

        # ----- LINE-TO-GROUND FAULT -----
        if fltlg:
            df_rows.append(
                {
                    "bus": fbus,
                    "type": "LG",
                    "ia1": current_magnitude(scfmt, rlst.fltlg[i].ia1),
                    "ia2": current_magnitude(scfmt, rlst.fltlg[i].ia2),
                    "ia0": current_magnitude(scfmt, 3 * rlst.fltlg[i].ia0),  # como tu reporte
                    "ia": current_magnitude(scfmt, rlst.fltlg[i].ia),
                    "ib": current_magnitude(scfmt, rlst.fltlg[i].ib),
                    "ic": current_magnitude(scfmt, rlst.fltlg[i].ic),
                }
            )

        create_txt_report(report, rlst, flt3ph, fltlg, scunit, scfmt, clnhdr, fbus, i)

    df = pd.DataFrame(df_rows)
    excel_path = rptfile.replace(".txt", ".xlsx")
    df.to_excel(excel_path, index=False)
    print("DataFrame guardado en:", excel_path)

    finalize_report(report, units, nfbus, rptfile, rptfile_h, rlst, scfmt)

    return df


def create_txt_report(report, rlst, flt3ph, fltlg, scunit, scfmt, clnhdr, fbus, i):
    report("           <--ia1--> <--ia2--> <--ia0--> <--ia---> <--ib---> <--ic--->\n")
    report(clnhdr)
    if flt3ph:
        ttxt = "%6d" % fbus
        spc = "3PH"
        ia1 = current_magnitude(scfmt, rlst.flt3ph[i].ia1)
        ia2 = current_magnitude(scfmt, rlst.flt3ph[i].ia2)
        ia0 = current_magnitude(scfmt, rlst.flt3ph[i].ia0)
        ia = current_magnitude(scfmt, rlst.flt3ph[i].ia)
        ib = current_magnitude(scfmt, rlst.flt3ph[i].ib)
        ic = current_magnitude(scfmt, rlst.flt3ph[i].ic)
        tmptxt = (
            "%(ttxt)s %(spc)s %(ia1)9.2f %(ia2)9.2f %(ia0)9.2f %(ia)9.2f %(ib)9.2f %(ic)9.2f \n"
            % vars()
        )
        report(tmptxt)

    if fltlg:
        if flt3ph:
            ttxt = 6 * " "
        else:
            ttxt = "%6d" % fbus
        spc = " LG"
        ia1 = current_magnitude(scfmt, rlst.fltlg[i].ia1)
        ia2 = current_magnitude(scfmt, rlst.fltlg[i].ia2)
        ia0 = current_magnitude(scfmt, 3 * rlst.fltlg[i].ia0)
        ia = current_magnitude(scfmt, rlst.fltlg[i].ia)
        ib = current_magnitude(scfmt, rlst.fltlg[i].ib)
        ic = current_magnitude(scfmt, rlst.fltlg[i].ic)
        tmptxt = (
            "%(ttxt)s %(spc)s %(ia1)9.2f %(ia2)9.2f %(ia0)9.2f %(ia)9.2f %(ib)9.2f %(ic)9.2f \n"
            % vars()
        )
        report(tmptxt)

    report("\nTHEVENIN IMPEDANCE (pu), X/R\n")
    z1str = encode_complex_number_xbyr(rlst.thevzpu[i].z1)
    z1str = "Z1: " + z1str
    if fltlg:
        z2str = encode_complex_number_xbyr(rlst.thevzpu[i].z2)
        z2str = "Z2: " + z2str
        z0str = encode_complex_number_xbyr(rlst.thevzpu[i].z0)
        z0str = "Z0: " + z0str
        tmptxt = "%(z1str)s    %(z2str)s    %(z0str)s\n" % vars()
    else:
        tmptxt = "%(z1str)s\n" % vars()
    report(tmptxt)

    if scunit != "pu":
        report("\nTHEVENIN IMPEDANCE (ohms), X/R\n")
        z1str = encode_complex_number_xbyr(rlst.thevz[i].z1)
        z1str = "Z1: " + z1str
        if fltlg:
            z2str = encode_complex_number_xbyr(rlst.thevz[i].z2)
            z2str = "Z2: " + z2str
            z0str = encode_complex_number_xbyr(rlst.thevz[i].z0)
            z0str = "Z0: " + z0str
            tmptxt = "%(z1str)s    %(z2str)s    %(z0str)s\n" % vars()
        else:
            tmptxt = "%(z1str)s\n" % vars()
        report(tmptxt)

    tmptxt = 110 * "-"
    report(tmptxt)
    report("\n")


def finalize_report(report, units, nfbus, rptfile, rptfile_h, rlst, scfmt):
    # Maximum Fault Currents
    inam = ["ia1", "ia2", "ia0", "ia", "ib", "ic"]
    unitstr = units.center(11)
    unitstr = ""
    for each in ["ia1", "ia2", "ia0", " ia", " ib", " ic"]:
        t = each + "(" + units + ")"
        t = " " + t.center(9) + " "
        unitstr += t

    clnhdr = "   BUS  " + unitstr + "  Description\n"
    report("\nBREAKER DUTY CURRENTS\n")
    report(clnhdr)
    for i in range(nfbus):
        fbus = rlst.fltbus[i]
        ia1 = current_magnitude(scfmt, rlst.maxflt[i].ia1)
        ia2 = current_magnitude(scfmt, rlst.maxflt[i].ia2)
        ia0 = current_magnitude(scfmt, rlst.maxflt[i].ia0)
        ia = current_magnitude(scfmt, rlst.maxflt[i].ia)
        ib = current_magnitude(scfmt, rlst.maxflt[i].ib)
        ic = current_magnitude(scfmt, rlst.maxflt[i].ic)
        dsc = rlst.maxfltdsc[i]
        tmptxt = (
            "%(fbus)6d   %(ia1)9.2f  %(ia2)9.2f  %(ia0)9.2f  %(ia)9.2f  %(ib)9.2f  %(ic)9.2f   %(dsc)s\n"
            % vars()
        )
        report(tmptxt)

    # ------------------------------------------------------------------------------------------------
    if rptfile:
        rptfile_h.close()
        print("\n Done .... ASCC FAULT Report saved to file %s" % rptfile)
