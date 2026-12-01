
from django.shortcuts import render 
from django.views.generic import View
from django.http import HttpResponse,JsonResponse
import json,uuid
from . models import Order,OrderItem,Product,OrderStatus
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404,redirect
import random
from core . payment_integration . paystack import initialize_payment,verify_payment,to_kobo



class OrderView(LoginRequiredMixin,View):


    def create_order(self,form_details,cart):

        full_name = form_details["full_name"]
        email = form_details["email"]
        phone_number = form_details["phone_number"]
        delivery_address = form_details["delivery_address"]
        payment_method = form_details["payment_method"]

        order = Order.objects.create(
            user = self.request.user,
            full_name=full_name,
            email=email,
            phone_number=phone_number)

        OrderStatus.objects.create(order=order,status="created")  
        
        for cartitem in cart:
            
            try:
                product = Product.objects.get(pk=cartitem["product_id"])
                product_price = product.price
                
            except Exception as e:
                print(f"PRODUCT ERROR: {e}")
                continue    
            OrderItem.objects.create(
                # product__pk = cartitem["product_id"],
                product_id = cartitem["product_id"],
                order= order,
                quantity=cartitem["product_qty"],
                price=product_price
            )

        print(order.order_items.count())    
        return order


    def post(self,request,*args,**kwargs):

        data = json.loads(request.body)

        cart = data["cart"]
        form_details = data["form_details"]

        order = self.create_order(form_details,cart)
        
        print(order.order_id)
        print("ORDER CREATED")

        return JsonResponse({"order_id":order.order_id,
                             "status": 200})



class PaymentView(LoginRequiredMixin,View):

    template_name = "payment.html"

    def get(self,request,*args,**kwargs):

        order_id = kwargs["order_id"]
        # order = Order.objects.get(order_id=order_id)
        order = get_object_or_404(Order,order_id=order_id,user=request.user)

        context = {
            "order":order
        }

        return render(request,self.template_name,context)

    def post(self,request,*args,**kwargs):

        order_id = kwargs["order_id"]
        # order = Order.objects.get(order_id=order_id,user=request.user)
        # GET ORDER OBJECT THAT ALSO BELONGS TO THE USER
        order = get_object_or_404(Order,order_id=order_id,user=request.user)

        latest = order.latest_status
        # CHECK IF ORDER IS EMPTY OR ALREADY PAID
        if latest is None:
            return redirect("product-list")

        if latest.status == "paid":
            return redirect("product-list")

        if order.total <= 0:
            return HttpResponse("This order has no items.", status=400)

        # GENERATE REFERENCE FOR PAYSTACK

        reference = f"ORD-{uuid.uuid4().hex[:12]}"

        order.payment_reference = reference
        order.save()

        try:
            payment_url = initialize_payment(order.email,order.total,reference)
            return redirect(payment_url)
        except Exception as e:
            print(f"Paystack Error: {e}") 
            return HttpResponse("Could not start payment. Please try again.", status=502)  

        # OrderStatus.objects.create(order=order,status="paid")

        # return HttpResponse("ORDER PAID")


class PaymentVerifyView(LoginRequiredMixin,View):

    template_name = "payment-success.html"

    def get(self,request,*args,**kwargs):

        reference = request.GET.get("reference") 
        # NO REFERENCE IN THE ADDRESS
        if not reference:
            return HttpResponse("No payment reference found.", status=400)

        order = get_object_or_404(Order,payment_reference=reference,user=request.user)

        paid_context = {
                    "order": order,
                    "title": "ORDER ALREADY PAID..",
                    "sub_title": """CONTINUE SHOPPING TO STAY UPDATED""",
        }

        # ALREADY PAID
        latest = order.latest_status
        if latest is not None and latest.status == "paid":
            return render(request,self.template_name,paid_context)

        # CONFIRM PAYMENT
        try:
            payment_success = verify_payment(reference)

        except Exception as e:
            print(f"Paystack Error: {e}") 
            return HttpResponse("VERIFICATION FAILED")

        # CHECK CONFIRMATION
        if payment_success.get("status") != "success":
            return HttpResponse("Payment was not successful.")

        if payment_success.get("amount") != to_kobo(order.total):
            return HttpResponse("Payment amount does not match the order.")

        # MARK ORDER AS PAID
        OrderStatus.objects.create(order=order,status="paid") 

        context = {
            "order": order,
            "title": "Order placed successfully!",
            "sub_title": """Thank you for shopping with us. Your order has been
                            received and is being prepared.""",
        }

        return render(request,self.template_name,context)
               


class OrderTrackingView(LoginRequiredMixin,View):

    template_name = "order-tracking.html"

    def get(self,request,*args,**kwargs):

        order_id = kwargs["order_id"]
        order = get_object_or_404(Order,order_id=order_id,user=request.user)


        context = {"order":order}
        return render(request,self.template_name,context)
