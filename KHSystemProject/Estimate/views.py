from django.shortcuts import render,redirect
import itertools
import pdfkit
from num2words import num2words
from django.conf import settings
from datetime import datetime
from .forms import EstimateForm
from KHSystemApp.models import *
from Estimate.utilities.utility import prepare_estimate_display,amount_calculation
from Estimate.utilities.resources import res
from Estimate.utilities.styles import *
from Estimate.utilities.fonts import *
from django.http import HttpResponse,FileResponse
from reportlab.platypus import Table,TableStyle,Paragraph,Image,SimpleDocTemplate
from reportlab.lib import colors
import io
from reportlab.pdfgen import canvas
from django.core.files.storage import FileSystemStorage
from reportlab.lib.styles import getSampleStyleSheet
########## Register Fonts.
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
# Create your views here.
#-------------------------------------------------#
#Estimate (step2 Section.)
#-------------------------------------------------#
def estimate_ui(request,id=0):
        if request.method=="GET":              
            if id==0:
                form=EstimateForm()
            else:
                obj_estimate=Estimate.objects.get(pk=id)
                form=EstimateForm(instance=obj_estimate)
            return render(request,"Estimate/estimate_ui.html",{'form':form})
        else: 
            if id==0:
              form=EstimateForm(request.POST)
            else: 
              obj_estimate=Estimate.objects.get(pk=id)
              form=EstimateForm(request.POST,instance=obj_estimate)
            if form.is_valid():
              form.save()
            if id==0:
               return redirect('/invoices/')
            else:
                est=Estimate.objects.get(pk=id)
                return redirect('/invoices/')
                              
def estimate_d(request,id):
        invc=getEstimate(id)
        invc.delete()
        return redirect('/invoices/')

def isTaxableEstimate(id):
  est=getEstimate(id)
  signal=False
  if est.estimateType.isTaxable:
    signal=True
  return signal

def isfullyPaid(id):
  inv=getInvoice(id)
  signal=False
  if inv.advancepayment==100:
    signal=True
  return signal

def isReimbursedEstimate(id):
  inv=getInvoice(id)
  signal=False
  if inv.taxauthority.isReimbursed:
    signal=True
  return signal

def rem_line(advPy,amt,total_tax,tax_auth,isForPdf):
  txt_display=str(
                  str(advPy)
                  +'''% Advance Payment Received of Net Amount Rs'''
                  +point_comma_adjustments(amt*advPy/100.0)+'''<br/>'''
                  +str(str(100.0-advPy))
                  +'''% Remaining Balance Payment Required of the Net Amount Rs  '''
                  +point_comma_adjustments(amt-(amt*advPy/100.0))
                  +'''  Rs  '''
                  +point_comma_adjustments(total_tax)
                  +'''  '''
                  +tax_auth
                  +''' on Net Amount Of '''
                  +point_comma_adjustments(amt)
                  +'''  Rs  '''
                  +point_comma_adjustments(total_tax+round(amt-(amt*advPy/100.0)))
                )
  if isForPdf:
    txt_display=Paragraph('''<para align=center><font size=8><b><u>Note:</u></b><br/>'''+txt_display+'''</font></para>''')

  return txt_display

#advance Payment %,
def adv_line(advPy,amt,total_tax,tax_auth,isForPdf):
  txt_display=str(
                  str(advPy)
                 +'''% Advance Payment Required of Net Amount Rs'''
                 +point_comma_adjustments(amt*advPy/100.0)+'''<br/>'''
                 +str(str(100.0-advPy))
                 +'''% Remaining Balance Payment of the Net Amount Rs  '''
                 +point_comma_adjustments(amt-(amt*advPy/100.0))
                 +'''  Rs  '''
                 +point_comma_adjustments(total_tax)
                 +'''  '''
                 +tax_auth
                 +''' on '''
                 +point_comma_adjustments(amt)
                 +'''  Rs  '''
                 +point_comma_adjustments(total_tax+round(amt-(amt*advPy/100.0)))
                 )
  if isForPdf:
    txt_display=Paragraph('''<para align=center><font size=8><b><u>Note:</u></b><br/>'''+txt_display+'''</font></para>''')
  return txt_display

def estimate_v_rem(request,id):
  estAdvRem=previewEstDtls(id,False)
  est=getEstimate(id)
  ctx={'values':estAdvRem.displayEstimateList,'details':estAdvRem.detail,'est_id':est.invoice.id,'est_details':estAdvRem.estimateFinal}     
  return render(request,"Estimate/estimate_display.html",ctx)

def estimate_preview(request,id):
  estAdvRem=previewEstDtls(id,True)
  est=getEstimate(id)
  ctx={'values':estAdvRem.displayEstimateList,'details':estAdvRem.detail,'est_id':est.invoice.id,'est_details':estAdvRem.estimateFinal}     
  return render(request,"Estimate/estimate_display.html",ctx)

def previewEstDtls(id,isAdv):
  est=getEstimate(id)
  inv=getInvoice(id)
  ############################
  display_estimate_list=[]
  display_estimate_list=estimate_display_calculation(id,True)
  ############################
  proj_cost=round(amount_calculation(est.amount))
  discount__=round(discount_offered(proj_cost,inv.discountOffered))
  amt=proj_cost-discount__
  total_tax=0.0
  tax_auth_dis=' '

  if isTaxableEstimate(id):
    tax_auth_dis=str(est.invoice.taxauthority.taxauthority)
    total_tax=sales_tax(amt,est.invoice.taxauthority.taxrate)
  else:
    tax_auth_dis=' '
    total_tax=0.0
  total_cost=amt+total_tax
  detail=detail_estimate_display(id,(round(total_cost)),est.reference) 
  note_text=' '

  if isfullyPaid(id):
    note_text=' '
  else:
    if isReimbursedEstimate(id):
      if isAdv:
        note_text=adv_line(inv.advancepayment,amt,total_tax,tax_auth_dis,False)
      else:
        note_text=rem_line(inv.advancepayment,amt,total_tax,tax_auth_dis,False)  
    else:
      if isAdv:
        note_text=adv_line(inv.advancepayment,total_cost,total_tax,tax_auth_dis,False)
      else:
        note_text=rem_line(inv.advancepayment,total_cost,total_tax,tax_auth_dis,False)

  estimate_final=estimateDisplayDetails(round(discount__)
                                        ,str('Discount('+str(round(inv.discountOffered,1))+'%)')
                                        ,note_text
                                        ,round(amt)
                                        ,round(total_tax)
                                        ,tax_auth_dis
                                        ,round(total_cost)
                                        )
  estAdvRem=estimatePreviewAdvRem(display_estimate_list,detail,estimate_final)
  return estAdvRem

#########################################################################################
#########################################################################################
#########################################################################################
## helper method 
def detail_estimate_display(id,estimateAmount,reference_):
  inv=getInvoice(id)
  vnd=Vendor.objects.get(pk=inv.vendors.id)
  #later to be converted to words.
  amountinwords=str(num2words(estimateAmount)+' Rupees Only--')
  ####
  detail=detailsDisplay( 
                          inv.title,inv.fishbowlid,reference_,
                          inv.submissionToClientDate,
                          inv.submissionToClientDate.strftime('%B'),
                          inv.vendorInvoiceId,
                          vnd.name,
                          amountinwords
                        )
  return detail
#Helper method for displaying
def estimate_display_calculation(id,isForPreview):
    est=getEstimate(id)
    inv=getInvoice(id)
    txauthy=getTaxAuthority(inv.taxauthority.id)
    display_estimate_list=[]
    #display_estimate_list=prepare_estimate_display(est.description,est.quantity,est.rate,est.amount,est.estimateFormat,txauthy.taxauthority)
    display_estimate_list=prepare_estimate_display(est.description,est.quantity,est.rate,est.amount,est.estimateFormat,txauthy,isForPreview)
    return display_estimate_list

def file_name(id):
   inv=Invoices.objects.get(pk=id)
   file_name=str('attachment; filename='+inv.title+'.pdf')
   return file_name

def file_name_only(id):
  inv=Invoices.objects.get(pk=id)
  file_name=str(inv.title+'.pdf')
  return file_name

def logo_stamp_fishbowl(path_):
   img=Image(path_)
   img.drawWidth=100
   img.drawHeight=60
   return img

def getEstimate(id):
  est=Estimate.objects.get(pk=id)
  return est

def getInvoice(id):
  inv=Invoices.objects.get(pk=id)
  return inv

def getTaxAuthority(id):
  taxauthy=TaxAuthority.objects.get(pk=id)
  return taxauthy

def flow_obj_for_display(id,isAdv):
  pdfmetrics.registerFont(TTFont('MainFont', 'static\_fonts\BOD_R.TTF'))
  flow_obj=[] 
  est=getEstimate(id)
  inv=getInvoice(id)
  proj_cost=round(amount_calculation(est.amount))
  discount__=round(discount_offered(proj_cost,inv.discountOffered))
  amt=proj_cost-discount__

  total_tax=0.0
  tax_auth_dis=' '

  if isTaxableEstimate(id):
    tax_auth_dis=str(est.invoice.taxauthority.taxauthority+'('+str(est.invoice.taxauthority.taxrate)+'%)')
    total_tax=sales_tax(amt,est.invoice.taxauthority.taxrate)
  else:
    tax_auth_dis=' '
    total_tax=0.0
  total_cost=amt+total_tax
  detail=detail_estimate_display(id,round(total_cost),est.reference)

  txt_est=Paragraph('''<para align=center><font size=8><strong>Estimate</strong></font></para>''')
  checkby_data=[
                ['To be charged to(filled by Jazz Mkt Dept)',[]],
                [[txt_est],[]],
                ['Estimate#',str(detail.fb_est_no),'Ref',str(detail.ref)],
                ['Date:',str(detail.dt),'Month',str(detail.mnt)],
                ['Vendor Est#',str(detail.vnd_est_no),[],[]],
                ['Vendor Name',str(detail.vnd_name),[],[]],
               ]
  tbl_checkedBy=Table(checkby_data,colWidths=[66,66])
  tbl_checkedBy_style=TableStyle([
                                   ('GRID',(0,0),(-1,-1),0.7,colors.black),
                                   ('ALIGN',(0,1),(-2,-5),'CENTER'),
                                   ('SPAN',(0,0),(-2,-6)),
                                   ('SPAN',(0,1),(-1,-5)),
                                   ('SPAN',(1,5),(-1,-1)),
                                   ('SPAN',(1,4),(-1,-2)),                           
                                   ('BOX',(0,1),(-1,-5),0.0,colors.white),
                                   ('LINEABOVE',(0,1),(-1,-5),0.7,colors.black),
                                   ('LINEABOVE',(0,2),(-1,-3),0.7,colors.black),
                                   #('FONTNAME',(0,0),(-1,-1),'MainFont'),
                                   ('FONTSIZE',(0,0),(-1,-1),8),
                                 ])
  tbl_checkedBy.setStyle(tbl_checkedBy_style)
  header_data=[
                [[[[logo_stamp_fishbowl(res.FISHBOWL_LOGO_PATH)]],[res.ESTIMATE_ADDRESS]],tbl_checkedBy],
                [str('Title:'+detail.title),[]]
              ]
  tbl_header=Table(header_data,colWidths=[260,260])
  flow_obj.append(tbl_header)
  #main estimate display section.
  estimate_main_data=main_estimate_data(id,inv.discountOffered,discount__,False)
  note_text=' '
  if isfullyPaid(id):
    note_text=' '
  else:
    if isReimbursedEstimate(id):
      if isAdv:
        note_text=adv_line(inv.advancepayment,amt,total_tax,tax_auth_dis,True)
      else:
        note_text=rem_line(inv.advancepayment,amt,total_tax,tax_auth_dis,True)  
    else:
      if isAdv:
        note_text=adv_line(inv.advancepayment,total_cost,total_tax,tax_auth_dis,True)
      else:
        note_text=rem_line(inv.advancepayment,total_cost,total_tax,tax_auth_dis,True)
  
  estimate_main_data.append(['',note_text,'','','',''])
  flow_obj.append(main_display_table(estimate_main_data))
  ################################
  flow_obj.append(total_cal_section(proj_cost,discount__,tax_auth_dis,total_tax,True,not isAdv,inv.advancepayment,est.invoice.taxauthority.isReimbursed))
  flow_obj.append(amount_in_words(detail.amountInwords))
  flow_obj.append(company_rules(res.TXT_ESTIMATE_SPECIFIC))
  flow_obj.append(company_address())
  return flow_obj

# Main Table Data. 
def main_display_table(table_data):
  tbl=Table(table_data,colWidths=[35,230,30,80,90,80])
  tbl_style=TableStyle([
                        ('BOX',(0,0),(-1,-1),0.7,colors.black),
                        ('LINEBEFORE',(0,0),(-1,-1),0.7,colors.black),
                        ('LINEABOVE',(0,0),(-1,-1*(len(table_data)-1)),0.7,colors.black),
                        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),
                        ('ALIGN',(0,0),(-1,-1),'CENTER'),
                        #('FONTNAME',(0,0),(-1,-1),'MainFont'),
                        ('FONTSIZE',(0,0),(-1,-1),6),
                       ])      
  tbl.setStyle(tbl_style)
  return tbl

# Details Section. Main Estimate,Reinv display section.
def main_estimate_data(id,discount_offered,discount__,isReimb):
  display_estimate_list=[]
  display_estimate_list=estimate_display_calculation(id,False)
  table_data=[[para_tag('S.No'),para_tag('Details'),para_tag('Qty'),para_tag('Rate(Rs)'),para_tag('Tax Rate'),para_tag('Amount Rs')],]
  if isReimb:
    row_dta=[' ','Being Reimbursement of following Expenses :-',' ',' ',' ',' ' ]
    table_data.append(row_dta)
  for dta in display_estimate_list:
    rowData=[]
    txt_des=''
    if dta.isHeader:
      txt_des=Paragraph('''<font size=6><strong>'''+dta.description+'''</strong></font>''')
    else:
      txt_des=Paragraph('''<font size=6>'''+dta.description+'''</font>''')
     
    #txt_taxrate=Paragraph('''<font size=6>'''+dta.taxrate+'''</font>''')
    txt_taxrate=dta.taxrate
    rowData=[dta.serial_no,txt_des,dta.qty,dta.rate,txt_taxrate,dta.amount]
   
    table_data.append(rowData)
  
  if discount_offered>0:
    txt_discount_txt=Paragraph('''<para><font size=6><strong>Discount( '''+str(round(discount_offered)) +'''%    )</strong></font></para>''')
    discount_row=['',txt_discount_txt,'','','',point_comma_adjustments(discount__)]  
    table_data.append(discount_row)
  return table_data


## Total section.
def total_cal_section(proj_cost,discount__,taxAuth,sales_tax__,isEstimate,isFromRemaining,advPercentage,isReimbursed):

  preview_txt=' '
  if isEstimate:
    preview_txt='Total Cost Rs'
  else:
    preview_txt='Total Amount Rs'

  tbl_total_display_data=[
                          [para_tag('Cost Rs'),point_comma_adjustments(proj_cost-discount__)],
                          [para_tag(taxAuth),point_comma_adjustments(sales_tax__)],
                          [para_tag(preview_txt),point_comma_adjustments(proj_cost-discount__+sales_tax__)],
                         ]
  if isFromRemaining:
    amt_dis=' '
    if isReimbursed:
        amt_dis=point_comma_adjustments((((100-advPercentage)/100.0)*(proj_cost-discount__))+sales_tax__)
    else:
        amt_dis=point_comma_adjustments(((100-advPercentage)/100.0)*(proj_cost-discount__+sales_tax__))
     
    tbl_total_display_data.append([para_tag(str(100-advPercentage)+'% Remaning Balance Payment Required'),amt_dis])
    
  tbl_total_display=Table(tbl_total_display_data,colWidths=[465,80])
  tbl_total_display_style=TableStyle([
                                     ('GRID',(0,0),(-1,-1),0.7,colors.black),
                                     ('ALIGN',(0,0),(-1,-1),'RIGHT'),
                                     #('FONTNAME',(0,0),(-1,-1),'MainFont'),
                                     ('FONTSIZE',(0,0),(-1,-1),7), 
                                    ])
  tbl_total_display.setStyle(tbl_total_display_style)
  return tbl_total_display

def point_comma_adjustments(amt):
  amt=round(amt)
  rem_txt=f'{float(amt):,}'
  rem_txt=str(rem_txt+'0')
  return rem_txt


## Amount In Words Estimate,Reimbursement Specific.
def amount_in_words(txt):
  amt_words_txt=Paragraph('''<para><font size=6.5><b>Amount In Words:</b>'''+ txt.title() +'''</font></para>''')
  company_txt=Paragraph('''<para><font size=7>For Pakistan Mobile Communications Limited.</font></para>''')
  amt_in_words_data=[
                     [[amt_words_txt],[],[logo_stamp_fishbowl(res.FISHBOWL_STAMP_PATH)]],
                     [company_txt],
                    ]
  tbl_amt_words=Table(amt_in_words_data,colWidths=[270,130,100])
  tbl_amt_style=TableStyle([
                            ('FONTNAME',(0,0),(-1,-1),'MainFont'),
                          ])
  return tbl_amt_words

## company rules text. Estimate,Reimbursement Specific. text input.
def company_rules(txt):
  tbl_company_rules_data=[
                          [txt],
                         ]
  tbl_company_rules=Table(tbl_company_rules_data)
  tbl_style=TableStyle([
                        ('FONTNAME',(0,0),(-1,-1),'MainFont'),
                      ])
  tbl_company_rules.setStyle(tbl_style)
  return tbl_company_rules

#for estimate,reimbursement invoice.
def company_address():
  tbl_company_addr_data=[
                          [res.REGIONAL_OFFICE_ISL,res.REGIONAL_OFFICE_KHR,res.HEAD_OFFICE],
                        ]
  tbl_company_addr=Table(tbl_company_addr_data)
  tbl_style=TableStyle([
                        ('FONTNAME',(0,0),(-1,-1),'MainFont'),
                        ('LINEBELOW',(0,0),(-1,-1),6,colors.yellow),
                        ('LINEBEFORE',(1,0),(-1,-1),2,colors.yellow),
                       ])
  tbl_company_addr.setStyle(tbl_style)
  return tbl_company_addr


###############################################################
#### To return estimate to merge with other steps. object #####
###############################################################
###############################################################
###############################################################


def pdf_file_response(id,isAdv):
   response = HttpResponse(content_type='application/pdf')
   response['Content-Disposition'] = file_name(id)
   pdf=SimpleDocTemplate(response)
   flow_obj=flow_obj_for_display(id,isAdv)
   pdf.build(flow_obj)
   return response


def para_tag(txt):
  txt_para=Paragraph('''<para align=center><font size=7><b>'''+txt+'''</b></font></para>''')
  return txt_para



def para_tag_bottom(txt):
  txt_para=Paragraph('''<para align=right><font face="MainFont" size=7><b>'''+txt+'''</b></font></para>''')
  return txt_para


def amount_Words(amt):
  return amt


def discount_offered(amt,discount_rate):
  return amt*discount_rate/100.0

def sales_tax(amt,tax_rate):
  return amt*tax_rate/100.0


def estimate_pdf_adv(request,id):
  response=pdf_file_response(id,True)
  return response

def estimate_pdf_rem(request,id):
  response=pdf_file_response(id,False)
  return response

class detailsDisplay:
  def __init__(self,title,fb_est_no,ref,dt,mnt,vnd_est_no,vnd_name,amountInwords):
    self.title=title
    self.fb_est_no=fb_est_no
    self.ref=ref
    self.dt=dt
    self.mnt=mnt
    self.vnd_est_no=vnd_est_no
    self.vnd_name=vnd_name
    self.amountInwords=amountInwords

class estimatePreviewAdvRem:
  def __init__(self,displayEstimateList,detail,estimateFinal):
    self.displayEstimateList=displayEstimateList
    self.detail=detail
    self.estimateFinal=estimateFinal

class estimateDisplayDetails:
  def __init__(self,discount,discount_txt,note_text,cost,sales_tax,tax_authority_title,total_cost):
    self.discount=discount
    self.discount_txt=discount_txt
    self.note_text=note_text
    self.cost=cost
    self.sales_tax=sales_tax
    self.tax_authority_title=tax_authority_title
    self.total_cost=total_cost

    

    
    



      
   