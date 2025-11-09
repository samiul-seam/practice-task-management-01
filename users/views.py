from django.shortcuts import render, redirect, HttpResponse
from django.contrib.auth.models import Group
from django.contrib.auth import login, logout
from users.forms import CustomRegistrationForm, AssignRoleForm, CreateGroupForm, CustomPasswordChangeForm, CustomPasswordResetForm, CustomPasswordResetConfirmForm, EditProfileForm
from django.contrib import messages
from django.contrib import messages
from users.forms import LoginForm
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Prefetch
from django.contrib.auth.views import LoginView, PasswordChangeView, PasswordResetView, PasswordResetConfirmView
from django.views.generic import TemplateView, UpdateView
from django.urls import reverse_lazy
from django.contrib.auth import get_user_model
from django.views.generic.edit import CreateView , FormView
from django.contrib.auth.mixins import LoginRequiredMixin , PermissionRequiredMixin
from django.views.generic.base import View

User = get_user_model()

# Create your views here.


class EditProfileView(UpdateView):
    model = User
    form_class = EditProfileForm
    template_name = 'accounts/update_profile.html'
    context_object_name = 'form'

    def get_object(self):
        return self.request.user

    def form_valid(self, form):
        form.save()
        return redirect('profile')


def is_admin(user):
    return user.groups.filter(name='Admin').exists()


class SignUp(CreateView):
    form_class = CustomRegistrationForm
    template_name = 'registration/register.html'
    success_url = reverse_lazy('sign-in')

    def form_valid(self, form):
        user = form.save(commit=False)
        user.set_password(form.cleaned_data.get('password1'))
        user.is_active = False
        user.save()
        messages.success(self.request, 'A confirmation mail has been sent. Please check your email.')
        return redirect(self.success_url)

    def form_invalid(self, form):
        print("Form is not valid")
        return super().form_invalid(form)



""" also can do like this """
# class SignIn(FormView):
#     form_class = LoginForm

#     def form_valid(self, form):
#         user = form.get_user()
#         login(self.request, user)
#         return super().form_valid(form)
        
#     def form_invalid(self, form):
#         return self.render_to_response(self.get_context_data(form=form))
         
         

class CustomLoginView(LoginView):
    form_class = LoginForm

    def get_success_url(self):
        next_url = self.request.GET.get('next')
        return next_url if next_url else super().get_success_url()


class ChangePassword(PasswordChangeView):
    template_name = 'accounts/password_change.html'
    form_class = CustomPasswordChangeForm


@login_required
def sign_out(request):
    if request.method == 'POST':
        logout(request)
        return redirect('sign-in')
    
    
class ActiveUser(View):
    
    def get(self , request , token , user_id , *args, **kwargs):
        try:
            user = User.objects.get(id=user_id)
            if default_token_generator.check_token(user, token):
                user.is_active = True
                user.save()
                return redirect('sign-in')
            else:
                return HttpResponse('Invalid Id or token')

        except User.DoesNotExist:
            return HttpResponse('User not found')



class AdminDashboard(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    permission_required = 'auth.add_group'
    login_url = 'sign-in'
    template_name = 'admin/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        users = User.objects.prefetch_related(Prefetch('groups', queryset=Group.objects.all(), to_attr='all_groups')).all()
        for user in users:
            if user.all_groups:
                user.group_name = user.all_groups[0].name
            else:
                user.group_name = 'No Group Assigned'

        context['users'] = users
        return context

        
class AssignRole(LoginRequiredMixin, PermissionRequiredMixin, FormView):
    permission_required = 'auth.change_group'
    login_url = 'sign-in'
    template_name = 'admin/assign_role.html'
    form_class = AssignRoleForm
    success_url = reverse_lazy('admin-dashboard')
    pk_url_kwarg = 'user_id'

    def form_valid(self, form):
        user_id = self.kwargs.get('user_id')
        user = User.objects.get(id=user_id)

        role = form.cleaned_data.get('role')
        user.groups.clear()
        user.groups.add(role)

        messages.success(self.request, f"User {user.username} has been assigned to the {role.name} role.")
        return redirect(self.success_url)

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))



class CreateGroup(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = 'auth.add_group'
    login_url = 'sign-in'
    template_name = 'admin/create_group.html'

    def get_context_data(self, **kwargs):
        context = {}
        context["form"] = kwargs.get('form', CreateGroupForm())
        return context

    def get(self, request, *args, **kwargs):
        context = self.get_context_data()
        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        form = CreateGroupForm(request.POST)
        if form.is_valid():
            group = form.save()
            messages.success(request, f"Group '{group.name}' created successfully.")
            return redirect('create-group')
        else:
            context = self.get_context_data(form=form)
            return render(request, self.template_name, context)



class GroupList(PermissionRequiredMixin , TemplateView , View):
    permission_required = 'auth.view_group'
    login_url = 'sign-in'
    template_name = 'admin/group_list.html'

    """ using TemplateView """
    # def get_context_data(self, **kwargs):
    #     context = super().get_context_data(**kwargs)
    #     context["groups"] = Group.objects.prefetch_related('permissions').all()
    #     return context
    
    """ using View """
    def get(self , request , *args, **kwargs):
        context = {}
        context['groups'] = Group.objects.prefetch_related('permissions').all()
        return render(request, self.template_name, context)
    
    """ using View 2 """
    # def get(self , request , *args, **kwargs):
    #     groups = Group.objects.prefetch_related('permissions').all()
    #     context = {'groups' : groups}
    #     return render(request, self.template_name, context)



class ProfileView(TemplateView):
    template_name = 'accounts/profile.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        context['username'] = user.username
        context['email'] = user.email
        context['name'] = user.get_full_name()
        context['bio'] = user.bio
        context['profile_image'] = user.profile_image

        context['member_since'] = user.date_joined
        context['last_login'] = user.last_login
        return context


class CustomPasswordResetView(PasswordResetView):
    form_class = CustomPasswordResetForm
    template_name = 'registration/reset_password.html'
    success_url = reverse_lazy('sign-in')
    html_email_template_name = 'registration/reset_email.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['protocol'] = 'https' if self.request.is_secure() else 'http'
        context['domain'] = self.request.get_host()
        print(context)
        return context

    def form_valid(self, form):
        messages.success(
            self.request, 'A Reset email sent. Please check your email')
        return super().form_valid(form)


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    form_class = CustomPasswordResetConfirmForm
    template_name = 'registration/reset_password.html'
    success_url = reverse_lazy('sign-in')

    def form_valid(self, form):
        messages.success(
            self.request, 'Password reset successfully')
        return super().form_valid(form)


""" 

    Admin
        - Sobkisui
    Manager
        - project
        - task create
    Employee
        - Task read
        - Task update
    
    Role Based Access Control (RBAC)

    
"""