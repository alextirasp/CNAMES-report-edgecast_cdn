'''
Generate csv report of all cnames and corresponding origin URLs for the list of account numbers

alexander.tiraspolsky@verizondigitalmedia.com
Python 3
v3
Includes directory path for internal (CDN) origin

v2
Added option -n to define single AN

v1

Invocation:
method1: python3 CNAMEs_report.py -a <list_of_accounts.txt> -c <configuration.txt>
method2: python3 CNAMEs_report.py -n <single_AN> -c <configuration.txt>


- <list_of_accounts.txt> text file with account Hexid (AN) one per line. Every AN from this file will be processed by script to create CNAMEs and origins listing
- <configuration txt> text file with the following configuration lines:
	[portal settings]
	auth_token = <authorization token string>

'''



import sys
import os
import string
import csv
from datetime import datetime as dt
from argparse import ArgumentParser
from configparser import ConfigParser

missing_modules = []
try:
	import ujson as json
except ImportError:
	missing_modules.append('ujson')
try:
	import requests
	requests.packages.urllib3.disable_warnings()
except ImportError:
	missing_modules.append('requests')


if missing_modules != []:
	print('ERROR: You must have the following modules installed:')
	for module in missing_modules:
		print('\t',module)
	print("Try the following command: pip install", end=' ')
	for module in missing_modules:
		print(module, end=' ')
		print('\n')
	sys.exit()

config_file_sections = ['portal settings']	#sections allowed in <configuration txt> file

# The "headers" dict contains information that needs to be sent with every API request.
# The "authorization" and "host" fields are populated in "initialize_headers()".

headers = {
	'Accept'		:	'application/json',
	'Content-Type' 	: 	'application/json',
	'authorization' :	'',
	'host'			:	'api.edgecast.com'
}

CSV_headers = ['AN' ,'Account name','Platform' ,'CNAME' ,'Origin http', 'Origin https' ]

portal = {}			# populated from configuration file "portal settings" section
AN_list = []		# populated from AN_file
MIN_AN_LENGTH = 4
MAX_AN_LENGTH = 6



description = 'This script creates csv file with all CNAMES and Origins for every AN from the file (-a). Uses token from the file (-c)'
epilog = 'This script has minimal error checking. If you run into issues, the most likely reason is a misconfigured configuration file.'

def parse_inputs():
	parser = ArgumentParser(description = description, epilog = epilog)
	parser.add_argument('-a', '--AN_file', help = 'specify file name with the list of account numbers to report CNAMEs and Origins', type = str, dest = 'AN_file')
	parser.add_argument('-n', '--AccountNumber', help = 'specify account number to report CNAMEs and Origins', type = str, dest = 'AN')
	parser.add_argument('-c', '--config', help = 'specify a configuration file', type = str, dest = 'config')
	global args
	args = parser.parse_args()

	if not args.config:
		sys.exit('ERROR: You need to specifiy configuration file with "-c"')
	if not args.AN_file:
		if not args.AN:
			sys.exit('ERROR: You need to specify either file with list of account numbers with "-a" or single account number with "-n"')

def get_config():
	if os.path.exists(args.config):
		config = ConfigParser()
		config.optionxform = str	# maintain uppercase and lowercase in config file
		config.read(args.config)


		#[portal settings] section
		if config.options('portal settings') == ['auth_token']:
			portal['auth_token'] = config.get('portal settings', 'auth_token')
		else:
			sys.exit('ERROR: Configuration file [portal settings] should contain auth_token value')


		# apply configuration to request headers
		headers['authorization'] = 'TOK:' + portal['auth_token']


	else:
		sys.exit('ERROR: Configuration file does not exist: %s' % args.config)


def get_AN_list():
	try:
		file = open(args.AN_file, 'r', encoding='utf-8')
	except FileNotFoundError:
		print('ERROR: Account Numbers list file was not found: %s' % args.AN_file)
		sys.exit()
	except OSError(errno, strerror):
		print ('ERROR: %s when opening Account Numbers list file %s' % strerror, args.AN_file)
		sys.exit()

	for line in file:
		line=line.strip()
		if (len(line) == 0): continue	# ignore empty line
		elif (len(line) <MIN_AN_LENGTH):
			print('AN too short - %s - skipped' % line)
		elif (len(line) >MAX_AN_LENGTH):
			print('AN too long - %s - skipped' % line)
		else:
			if not all(c in string.hexdigits for c in line):
				print('Invalid AN - %s - skipped' % line)
				continue
			AN_list.append(line)

	file.close



def origins_list(AN, platform):
#returns list of origin records, each record is a tuple ("directory string", list of http URLs, list of https URLs, True)
	origins=[]

	url = 'https://api.edgecast.com/v2/mcc/customers/'+AN+'/origins/'+platform

	req = requests.get(url, headers = headers)

	#print 'Dumping AN ',AN,'\n'

	if req.status_code != 200:
		return( origins )

	origins_json = json.loads(req.text)

	for origin_json in origins_json:
		directory = origin_json["DirectoryName"]
		origin_http = []
		origin_https = []
		for hostname in origin_json["HttpHostnames"]:
			origin_http.append(hostname["Name"])
		for hostname in origin_json["HttpsHostnames"]:
			origin_https.append(hostname["Name"])
		origin_record=[directory, origin_http, origin_https, True]
		origins.append(origin_record)

	return( origins )


def cnames_list(AN, platform):
#returns list of cname records, each record is a tuple ("Cname", "Origin directory string", "Directory path")
	cnames = []

	url = url = 'https://api.edgecast.com/v2/mcc/customers/'+AN+'/cnames/'+platform

	req = requests.get(url, headers = headers)

	if req.status_code != 200:
		return( cnames )

	cnames_json = json.loads(req.text)

	for cname in cnames_json:
		if cname["OriginId"] > 0:
			origin_directory = cname["OriginString"].split('/')			# split directory from root
			cname_tuple = (cname["Name"], origin_directory[2], cname["DirPath"])
		else:
			cname_tuple = (cname["Name"],'CDN_origin',cname["DirPath"])
		cnames.append(cname_tuple)

	return( cnames )


def main():
	parse_inputs()
	get_config()

	if args.AN_file:
		get_AN_list()
	else:
		AN_list.append(args.AN)

	if len(AN_list) == 0:
		sys.exit("No valid account numbers provided in the list file ")

	platforms = [('adn','ADN'),('httpsmall','HTTP Small'),('httplarge','HTTP Large')]

	config_report = [CSV_headers]
	#CSV_headers = ['AN' , 'Account name', 'Platform' ,'CNAME' ,'Origin http', 'Origin https' ]


	for AN_ID in AN_list:
		print (f'Account {AN_ID}:')

		#get Customer Name for this account
		url = 'https://' + headers['host'] + '/v2/reporting/customers/' + AN_ID + '/customername'
		r = requests.get(url, headers = headers)
		if r.status_code != 200:
			print( "Cannot retrieve customer name for AN", AN_ID, "Status code:", r.status.code)
			account_name = 'Unknown'
		else:
			account_name = json.loads(r.text).get('AccountName')



		for platform in platforms:

			print (f'\t {platform[1]}: ', end="", flush=True)

			r_origins = origins_list(AN_ID, platform[0])
			r_cnames = cnames_list(AN_ID, platform[0])

			num_origins = len(r_origins)
			num_cnames = len(r_cnames)

			if num_origins == 0:
				print(" No origins configured, ", end="", flush=True)
			else:
				print(f'{num_origins} Origins; ', end="", flush=True)
			if num_cnames == 0:
				print(" No cnames configured")
			else:
				print(f'{num_cnames} Cnames')

			#add all cnames
			for cname in r_cnames:
				r_line = [AN_ID, account_name, cname[0]]
				http_URLs = ''
				https_URLs = ''

				if cname[1] == 'CDN_origin':
					http_URLs = cname[1]+cname[2]

				else:
					if num_origins >0:
						for origin in r_origins:
							if cname[1] == origin[0]:
								http_URLs = ' '.join(origin[1])
								https_URLs = ' '.join(origin[2])
								origin[3] = False 					# mark origin as not orphan
								break

				r_line.append(http_URLs)
				r_line.append(https_URLs)

				config_report.append(r_line)

			#add orphaned origins
			if num_origins >0:
				for origin in r_origins:
					if origin[3]:
						http_URLs = ' '.join(origin[1])
						https_URLs = ' '.join(origin[2])
						r_line = [AN_ID, account_name, platform[1], ' ', http_URLs, https_URLs]
						config_report.append(r_line)

	#write out report as csv file
	report_file_name = 'CNAMEs_and_origins_report_'+dt.now().strftime('%Y-%m-%d_%H-%M')+'.csv'
	report_file = open(report_file_name, 'w', encoding='utf-8')
	report_writer = csv.writer(report_file)
	for line in config_report:
		report_writer.writerow(line)
	report_file.close

	print("\nYour configuration report is in file ", report_file_name)
	print("Done")

if __name__ == '__main__':
	main()






