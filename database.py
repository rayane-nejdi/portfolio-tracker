import typing
import pandas as pd

class Database:
    def __init__(self, excel_path: str) -> None:

        # Database
        self.excel_path = excel_path
        self.transactions_data: typing.Optional[pd.DataFrame] = None
        self.accounts_data: typing.Optional[pd.DataFrame] = None
        self.assets_data: typing.Optional[pd.DataFrame] = None

        

    def load_data(self) -> None:
        self.transactions_data = pd.read_excel('transaction_journal_example.xlsx', sheet_name='Transactions')
        self.accounts_data= pd.read_excel('transaction_journal_example.xlsx', sheet_name='Accounts')
        self.assets_data = pd.read_excel('transaction_journal_example.xlsx', sheet_name='Assets')

        # Converting the dates from transactions to pandas' datetime type
        pd.to_datetime(self.transactions_data['date'])

        # TO-DO: Check if the type of the data is valid


