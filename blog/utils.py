from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

def custom_exception_handler(exc, context):
    """
    Standardizes the error response format for all API errors.
    """
    # Call REST framework's default exception handler first,
    # to get the standard error response.
    response = exception_handler(exc, context)

    # Now add our own custom data
    if response is not None:
        custom_data = {
            'error': True,
            'status_code': response.status_code,
            'message': 'Xatolik yuz berdi',
            'details': response.data
        }
        
        # Try to extract a better message if available
        if isinstance(response.data, dict) and 'detail' in response.data:
            custom_data['message'] = response.data['detail']
            
        response.data = custom_data

    return response
